import urllib.request
import json

symbols = ['AAPL','MSFT','TSLA']
query = ','.join(symbols)
urls = [
    f'https://query1.finance.yahoo.com/v7/finance/quote?symbols={query}',
    f'https://query2.finance.yahoo.com/v7/finance/quote?symbols={query}',
]
for url in urls:
    print('URL:', url)
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        with urllib.request.urlopen(req, timeout=20) as response:
            data = response.read().decode('utf-8')
        print('LENGTH', len(data))
        try:
            parsed = json.loads(data)
            print('KEYS', parsed.keys())
            resp = parsed.get('quoteResponse', {})
            print('quoteResponse keys', resp.keys())
            results = resp.get('result', [])
            print('RESULTS length', len(results))
            for item in results:
                print({
                    'symbol': item.get('symbol'),
                    'regularMarketPrice': item.get('regularMarketPrice'),
                    'marketState': item.get('marketState'),
                    'quoteType': item.get('quoteType'),
                    'language': item.get('language'),
                })
        except Exception as e:
            print('JSON parse error', e)
            print(data[:1000])
    except Exception as e:
        print('REQUEST ERROR', e)
    print('---')
