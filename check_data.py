import yfinance as yf

def check_stock(symbol):
    print(f"Checking {symbol}...")
    ticker = yf.Ticker(symbol)
    info = ticker.info
    print("Info keys:", info.keys())
    print("Dividend Rate:", info.get('dividendRate'))
    print("Trailing Annual Dividend Rate:", info.get('trailingAnnualDividendRate'))
    print("Dividend Yield:", info.get('dividendYield'))
    print("Return on Equity:", info.get('returnOnEquity'))
    print("EBITDA:", info.get('ebitda'))
    print("Enterprise Value:", info.get('enterpriseValue'))
    print("Current Price:", info.get('currentPrice'))
    
if __name__ == "__main__":
    check_stock("PTT.BK")
