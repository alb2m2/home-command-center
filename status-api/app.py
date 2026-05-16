from flask import Flask, jsonify
import docker
import psutil
import platform
import time
import os
import re
import feedparser
import requests as http_req
from xml.etree import ElementTree as ET

app = Flask(__name__)

DISK_ROOT = '/rootfs' if os.path.exists('/rootfs') else '/'

FEEDS = [
    {'url': 'https://feeds.reuters.com/reuters/topNews',                'source': 'Reuters',  'bias': 'center'},
    {'url': 'http://feeds.bbci.co.uk/news/world/rss.xml',              'source': 'BBC',       'bias': 'center'},
    {'url': 'https://feeds.npr.org/1001/rss.xml',                      'source': 'NPR',       'bias': 'center-left'},
    {'url': 'https://moxie.foxnews.com/google-publisher/world.xml',    'source': 'Fox News',  'bias': 'right'},
    {'url': 'https://www.theguardian.com/world/rss',                   'source': 'Guardian',  'bias': 'left'},
    {'url': 'https://www.ajc.com/arc/outboundfeeds/rss/',              'source': 'AJC',       'bias': 'local'},
    {'url': 'https://www.wsbtv.com/news/local/rss.xml',                'source': 'WSB-TV',    'bias': 'local'},
    {'url': 'https://www.manutd.com/en/news/rss',                                                        'source': 'Man Utd',   'bias': 'manutd'},
    {'url': 'http://feeds.bbci.co.uk/sport/football/teams/manchester-united/rss.xml',                   'source': 'BBC Sport', 'bias': 'manutd'},
    {'url': 'https://www.manchestereveningnews.co.uk/sport/football/manchester-united-fc/?service=rss', 'source': 'MEN',       'bias': 'manutd'},
]

NC_USER    = os.environ.get('NC_USER', 'mohit')
NC_PASS    = os.environ.get('NC_PASS', '0ayKZDCf96dqqL')
NC_URL     = 'http://nextcloud'
NC_HOST    = os.environ.get('NC_HOST', '192.168.1.65:8090')
NC_BOOK    = 'family-contacts'

def parse_vcard(vcard_text):
    """Extract name, phone, title/role from a vCard string."""
    contact = {}
    for line in vcard_text.splitlines():
        line = line.strip()
        if line.startswith('FN:'):
            contact['name'] = line[3:]
        elif re.match(r'TEL[^:]*:', line):
            contact.setdefault('phone', line.split(':', 1)[1])
        elif line.startswith('TITLE:'):
            contact['role'] = line[6:]
        elif line.startswith('ORG:'):
            contact.setdefault('role', line[4:].replace(';', ' ').strip())
        elif line.startswith('NOTE:'):
            contact.setdefault('note', line[5:])
        elif line.startswith('EMAIL:'):
            contact.setdefault('email', line[6:])
    return contact if contact.get('name') else None

@app.route('/contacts')
def contacts():
    try:
        dav_url = f'{NC_URL}/remote.php/dav/addressbooks/users/{NC_USER}/{NC_BOOK}/'
        hdrs = {'Depth': '1', 'Host': NC_HOST}
        resp = http_req.request('PROPFIND', dav_url, auth=(NC_USER, NC_PASS), headers=hdrs, timeout=5)
        hrefs = re.findall(r'href>([^<]+\.vcf)<', resp.text)
        result = []
        for href in hrefs:
            vcf = http_req.get(f'{NC_URL}{href}', auth=(NC_USER, NC_PASS), headers={'Host': NC_HOST}, timeout=3)
            c = parse_vcard(vcf.text)
            if c:
                result.append(c)
        result.sort(key=lambda x: x.get('name', ''))
        resp_json = jsonify({'contacts': result})
        resp_json.headers['Access-Control-Allow-Origin'] = '*'
        return resp_json
    except Exception as e:
        r = jsonify({'contacts': [], 'error': str(e)})
        r.headers['Access-Control-Allow-Origin'] = '*'
        return r

FIXED_SYMBOLS = ['SPY', 'QQQ', 'DIA']
_stocks_cache = {'data': [], 'ts': 0}

from datetime import datetime, date
import re as _re

@app.route('/events')
def events():
    try:
        from datetime import datetime, date, timezone, timedelta
        from zoneinfo import ZoneInfo
        import re as re2

        TZ = ZoneInfo('America/New_York')
        now_local = datetime.now(TZ)
        # Midnight and end-of-day in local time, converted to UTC for CalDAV query
        start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        end_local   = now_local.replace(hour=23, minute=59, second=59, microsecond=0)
        start_utc = start_local.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        end_utc   = end_local.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')

        hdrs = {'Depth': '1', 'Host': NC_HOST}
        body = '''<?xml version="1.0"?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:prop><d:getetag/><c:calendar-data/></d:prop>
  <c:filter>
    <c:comp-filter name="VCALENDAR">
      <c:comp-filter name="VEVENT">
        <c:time-range start="''' + start_utc + '''" end="''' + end_utc + '''"/>
      </c:comp-filter>
    </c:comp-filter>
  </c:filter>
</c:calendar-query>'''
        cal_url = f'{NC_URL}/remote.php/dav/calendars/{NC_USER}/family/'
        resp = http_req.request('REPORT', cal_url,
            auth=(NC_USER, NC_PASS),
            headers={**hdrs, 'Content-Type': 'application/xml', 'Depth': '1'},
            data=body, timeout=6)
        # Parse VEVENT blocks
        vcals = re2.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', resp.text, re2.DOTALL)
        result = []
        for vc in vcals:
            summary  = (re2.search(r'SUMMARY:(.*)', vc) or ['',''])[1].strip() if re2.search(r'SUMMARY:(.*)', vc) else ''
            location = (re2.search(r'LOCATION:(.*)', vc) or ['',''])[1].strip() if re2.search(r'LOCATION:(.*)', vc) else ''
            dtstart  = (re2.search(r'DTSTART[^:]*:(.*)', vc) or ['',''])[1].strip() if re2.search(r'DTSTART[^:]*:(.*)', vc) else ''
            # Parse and convert to local time
            time_str = ''
            sort_key = ''
            if dtstart:
                t = re2.sub(r'[^0-9]', '', dtstart)
                if len(t) >= 12:
                    is_utc = dtstart.endswith('Z')
                    dt = datetime(int(t[0:4]), int(t[4:6]), int(t[6:8]),
                                  int(t[8:10]), int(t[10:12]),
                                  tzinfo=timezone.utc if is_utc else None)
                    if is_utc:
                        dt = dt.astimezone(TZ)
                    h, m = dt.hour, dt.minute
                    sort_key = f"{h:02d}{m:02d}"
                    ampm = 'AM' if h < 12 else 'PM'
                    h12 = h % 12 or 12
                    time_str = f"{h12}:{m:02d} {ampm}"
            if summary:
                result.append({'summary': summary, 'time': time_str, 'location': location, '_sort': sort_key})
        result.sort(key=lambda x: x['_sort'])
        for e in result:
            e.pop('_sort', None)
        r = jsonify({'events': result, 'date': now_local.strftime('%A, %B %d')})
        r.headers['Access-Control-Allow-Origin'] = '*'
        return r
    except Exception as e:
        r = jsonify({'events': [], 'error': str(e)})
        r.headers['Access-Control-Allow-Origin'] = '*'
        return r

@app.route('/stocks')
def stocks():
    global _stocks_cache
    try:
        import yfinance as yf
        now = time.time()
        # Cache 5 minutes
        if now - _stocks_cache['ts'] < 300 and _stocks_cache['data']:
            r = jsonify({'stocks': _stocks_cache['data']})
            r.headers['Access-Control-Allow-Origin'] = '*'
            return r

        # Top 5 most active via yfinance screener
        try:
            sc = yf.screen('most_actives', size=8)
            active = [q['symbol'] for q in sc.get('quotes', [])][:5]
        except Exception:
            active = ['AAPL', 'NVDA', 'MSFT', 'TSLA', 'GOOGL']

        all_syms = FIXED_SYMBOLS + [s for s in active if s not in FIXED_SYMBOLS]
        tickers = yf.Tickers(' '.join(all_syms))

        result = []
        for sym in all_syms:
            try:
                info = tickers.tickers[sym].fast_info
                price  = round(float(info.last_price or 0), 2)
                prev   = float(info.previous_close or price)
                change = round(price - prev, 2)
                pct    = round((change / prev * 100) if prev else 0, 2)
                result.append({
                    'symbol': sym,
                    'price':  price,
                    'change': change,
                    'pct':    pct,
                    'up':     change >= 0,
                    'fixed':  sym in FIXED_SYMBOLS,
                })
            except Exception:
                pass

        _stocks_cache = {'data': result, 'ts': now}
        r = jsonify({'stocks': result})
        r.headers['Access-Control-Allow-Origin'] = '*'
        return r
    except Exception as e:
        r = jsonify({'stocks': _stocks_cache['data'], 'error': str(e)})
        r.headers['Access-Control-Allow-Origin'] = '*'
        return r

@app.route('/news')
def news():
    items = []
    for feed_info in FEEDS:
        try:
            feed = feedparser.parse(feed_info['url'])
            for entry in feed.entries[:3]:
                items.append({
                    'title':  entry.get('title', ''),
                    'link':   entry.get('link', '#'),
                    'source': feed_info['source'],
                    'bias':   feed_info['bias'],
                })
        except Exception:
            pass
    resp = jsonify({'items': items})
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp

@app.route('/status')
def status():
    client = docker.from_env()

    containers = []
    for c in client.containers.list(all=True):
        containers.append({'name': c.name, 'status': c.status})

    mem  = psutil.virtual_memory()
    disk = psutil.disk_usage(DISK_ROOT)
    uptime_sec = int(time.time() - psutil.boot_time())
    days  = uptime_sec // 86400
    hours = (uptime_sec % 86400) // 3600
    mins  = (uptime_sec % 3600) // 60
    uptime_str = (f"{days}d " if days else "") + f"{hours}h {mins}m"

    try:
        with open('/host/hostname') as f:
            hostname = f.read().strip()
    except Exception:
        hostname = platform.node()

    # All partitions
    prefix = '/rootfs' if os.path.exists('/rootfs') else ''
    partition_map = [
        ('System',    prefix + '/'),
        ('Docker',    prefix + '/var/lib/docker'),
        ('Home',      prefix + '/home'),
        ('Nextcloud', prefix + '/mnt/nextcloud'),
    ]
    disks = []
    for label, path in partition_map:
        try:
            u = psutil.disk_usage(path)
            disks.append({
                'label':   label,
                'total':   round(u.total / 1024**3, 1),
                'used':    round(u.used  / 1024**3, 1),
                'percent': u.percent,
            })
        except Exception:
            pass

    system = {
        'hostname':     hostname,
        'cpu_percent':  psutil.cpu_percent(interval=0.5),
        'cpu_count':    psutil.cpu_count(),
        'ram_total':    round(mem.total   / 1024**3, 1),
        'ram_used':     round(mem.used    / 1024**3, 1),
        'ram_percent':  mem.percent,
        'disk_total':   round(disk.total  / 1024**3, 1),
        'disk_used':    round(disk.used   / 1024**3, 1),
        'disk_percent': disk.percent,
        'disks':        disks,
        'uptime':       uptime_str,
    }

    resp = jsonify({'containers': containers, 'system': system})
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8081, debug=False)
