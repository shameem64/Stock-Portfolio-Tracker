import urllib.request
import json
symbols=['AAPL','MSFT','TSLA']
url='https://query1.finance.yahoo.com/v7/finance/quote?symbols=' + ','.join(symbols)
print('url', url)
with urllib.request.urlopen(url, timeout=10) as response:
    data = json.load(response)
print('keys', data.keys())
results = data.get('quoteResponse', {}).get('result', [])
print('len', len(results))
for item in results:
    print(item.get('symbol'), item.get('regularMarketPrice'), item.get('marketState'), item.get('longName'))
