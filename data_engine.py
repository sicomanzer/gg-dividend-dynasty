import yfinance as yf
import pandas as pd
import numpy as np

# List of sample SET100 stocks (using .BK suffix for Yahoo Finance)
SET100_SYMBOLS = [
    "ADVANC.BK", "AOT.BK", "BBL.BK", "BDMS.BK", "BEM.BK", "BGRIM.BK", 
    "BH.BK", "BTS.BK", "CBG.BK", "CENTEL.BK", "COM7.BK", "CPALL.BK", 
    "CPF.BK", "CPN.BK", "CRC.BK", "DELTA.BK", "EA.BK", "EGCO.BK", 
    "GLOBAL.BK", "GPSC.BK", "GULF.BK", "HMPRO.BK", "INTUCH.BK", 
    "IVL.BK", "KBANK.BK", "KTB.BK", "KTC.BK", "LH.BK", "MINT.BK", 
    "MTC.BK", "OR.BK", "OSP.BK", "PTT.BK", "PTTEP.BK", "PTTGC.BK", 
    "RATCH.BK", "SAWAD.BK", "SCB.BK", "SCC.BK", "SCGP.BK", 
    "TISCO.BK", "TOP.BK", "TRUE.BK", "TTB.BK", "TU.BK", "WHA.BK"
]

def get_stock_data(symbols=SET100_SYMBOLS):
    """
    Fetches financial data for the given symbols from Yahoo Finance.
    Returns a DataFrame containing key metrics for Magic Formula and DDM.
    """
    data = []
    
    # Using Tickers object for batch fetching (though .info is still sequential often)
    # For a prototype, sequential .info access is acceptable for ~40 stocks.
    
    for symbol in symbols:
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # Extract metrics
            price = info.get('currentPrice')
            market_cap = info.get('marketCap')
            
            # Magic Formula Metrics
            # Proxy for ROC: Return on Equity (ROE) or Return on Assets (ROA)
            # Ideally: EBIT / (Net Working Capital + Net Fixed Assets)
            # Here we use ROE and ROA as quality indicators available in basic info
            roe = info.get('returnOnEquity', 0)
            roa = info.get('returnOnAssets', 0)
            
            # Proxy for Earnings Yield: EBITDA / Enterprise Value
            # Ideally: EBIT / Enterprise Value
            ebitda = info.get('ebitda', 0)
            ev = info.get('enterpriseValue', 0)
            
            earnings_yield = 0
            if ev and ev > 0 and ebitda:
                earnings_yield = ebitda / ev
            else:
                # Fallback for Financials/Banks where EV/EBITDA might be missing: Use 1 / PE
                pe = info.get('trailingPE')
                if pe and pe > 0:
                    earnings_yield = 1 / pe

            
            # DDM Metrics
            dividend_rate = info.get('dividendRate', 0)
            dividend_yield = info.get('dividendYield', 0)
            # Yahoo finance dividendYield is often 0.05 for 5% or 5 for 5%. 
            # From check: PTT yield 6.33 (likely %)
            
            # Growth proxies
            revenue_growth = info.get('revenueGrowth', 0)
            earnings_growth = info.get('earningsGrowth', 0)
            
            # Risk & Valuation Metrics (VI Enhancements)
            debt_to_equity = info.get('debtToEquity', 0) # In percentage (e.g., 150 for 1.5x)
            pe_ratio = info.get('trailingPE', 0)
            pb_ratio = info.get('priceToBook', 0)
            
            # Graham's Fair Value Inputs
            eps = info.get('trailingEps', 0)
            bvps = info.get('bookValue', 0)
            
            # Calculate Graham Number: Sqrt(22.5 * EPS * BVPS)
            graham_num = 0
            if eps and eps > 0 and bvps and bvps > 0:
                graham_num = np.sqrt(22.5 * eps * bvps)

            # Append to list
            if price: # Only add if we have a valid price
                data.append({
                    'Symbol': symbol.replace('.BK', ''),
                    'Price': price,
                    'Market Cap': market_cap,
                    'ROE': roe,
                    'ROA': roa,
                    'EBITDA': ebitda,
                    'EV': ev,
                    'Earnings Yield': earnings_yield,
                    'Dividend Rate': dividend_rate,
                    'Dividend Yield': dividend_yield,
                    'Payout Ratio': info.get('payoutRatio', 0),
                    'Revenue Growth': revenue_growth,
                    'Earnings Growth': earnings_growth,
                    'D/E (Ratio)': debt_to_equity / 100.0 if debt_to_equity else 0,
                    'P/E': pe_ratio,
                    'P/BV': pb_ratio,
                    'Graham Num': graham_num,
                    'Sector': info.get('sector', 'Unknown'),
                    'Industry': info.get('industry', 'Unknown')
                })
        except Exception as e:
            print(f"Error fetching {symbol}: {e}")
            continue
            
    df = pd.DataFrame(data)
    return df

def calculate_magic_formula_rank(df):
    """
    Calculates Magic Formula rank based on ROE (Quality) and Earnings Yield (Value).
    """
    if df.empty:
        return df
        
    # Rank by ROE (Descending)
    df['Rank_ROE'] = df['ROE'].rank(ascending=False)
    
    # Rank by Earnings Yield (Descending)
    df['Rank_EY'] = df['Earnings Yield'].rank(ascending=False)
    
    # Combined Rank (Lower is better)
    df['MF_Score'] = df['Rank_ROE'] + df['Rank_EY']
    df['MF_Rank'] = df['MF_Score'].rank(ascending=True)
    
    return df.sort_values('MF_Rank')

def calculate_ddm(price, dividend, growth_rate, required_rate):
    """
    Calculates Intrinsic Value using Gordon Growth Model.
    P = D * (1 + g) / (k - g)
    """
    if required_rate <= growth_rate:
        return 0 # Invalid if k <= g
        
    intrinsic_value = (dividend * (1 + growth_rate)) / (required_rate - growth_rate)
    return intrinsic_value

def get_historical_financials(symbol):
    """
    Fetches historical financials (Net Income, Revenue) and Dividends.
    Calculates CAGR for Net Income.
    """
    try:
        ticker = yf.Ticker(symbol)
        
        # Financials (Income Statement)
        fin = ticker.financials.T.sort_index()
        
        # Cashflow Statement
        cf = ticker.cashflow.T.sort_index()
        
        # Basic Financials
        net_income = fin['Net Income'] if 'Net Income' in fin.columns else pd.Series()
        
        # Moat Metrics: Margins
        gross_profit = fin['Gross Profit'] if 'Gross Profit' in fin.columns else pd.Series()
        total_revenue = fin['Total Revenue'] if 'Total Revenue' in fin.columns else pd.Series()
        
        gross_margin = (gross_profit / total_revenue) * 100 if not total_revenue.empty else pd.Series()
        net_margin = (net_income / total_revenue) * 100 if not total_revenue.empty else pd.Series()
        
        # Cash Flow Metrics: FCF
        op_cash_flow = cf['Operating Cash Flow'] if 'Operating Cash Flow' in cf.columns else pd.Series()
        capex = cf['Capital Expenditure'] if 'Capital Expenditure' in cf.columns else pd.Series()
        
        # FCF = Operating Cash Flow - CapEx (CapEx is usually negative in yfinance, so we add it? 
        # Wait, usually FCF = OCF - (-CapEx). 
        # Let's check: if CapEx is negative (-500), then OCF (1000) + CapEx (-500) = 500. Correct.)
        free_cash_flow = op_cash_flow + capex if not op_cash_flow.empty and not capex.empty else pd.Series()
        
        divs_yearly = ticker.dividends.resample('Y').sum()
        
        # EPS (Basic EPS)
        eps = fin['Basic EPS'] if 'Basic EPS' in fin.columns else pd.Series()

        # Calculate CAGR (Net Income)
        cagr = 0
        if len(net_income) >= 2:
            start_val = net_income.iloc[0]
            end_val = net_income.iloc[-1]
            years = len(net_income) - 1
            if start_val > 0 and end_val > 0:
                cagr = (end_val / start_val) ** (1 / years) - 1
                
        return {
            'net_income': net_income, 
            'dividends': divs_yearly, 
            'cagr': cagr,
            'free_cash_flow': free_cash_flow,
            'gross_margin': gross_margin,
            'net_margin': net_margin,
            'total_revenue': total_revenue,
            'op_cash_flow': op_cash_flow,
            'eps': eps
        }
    except Exception as e:
        print(f"Error fetching history for {symbol}: {e}")
        return None

def get_piotroski_f_score(symbol):
    """
    Calculates Piotroski F-Score (0-9) for a given symbol.
    Requires fetching Balance Sheet, Income Statement, and Cash Flow.
    """
    try:
        ticker = yf.Ticker(symbol)
        
        # Fetch Financials (Annual)
        bs = ticker.balance_sheet.T.sort_index() # Balance Sheet
        ins = ticker.financials.T.sort_index()   # Income Statement
        cf = ticker.cashflow.T.sort_index()      # Cash Flow
        
        if len(bs) < 2 or len(ins) < 2 or len(cf) < 2:
            return None, "Insufficient data history (need at least 2 years)"

        # Use the most recent year (Current) and previous year (Prior)
        curr_idx = bs.index[-1]
        prior_idx = bs.index[-2]
        
        # --- 1. Profitability (4 points) ---
        # 1.1 Return on Assets (ROA) > 0
        net_income = ins.loc[curr_idx, 'Net Income'] if 'Net Income' in ins.columns else 0
        total_assets = bs.loc[curr_idx, 'Total Assets'] if 'Total Assets' in bs.columns else 0
        avg_assets = (bs.loc[curr_idx, 'Total Assets'] + bs.loc[prior_idx, 'Total Assets']) / 2
        roa = net_income / avg_assets if avg_assets else 0
        score_roa = 1 if roa > 0 else 0
        
        # 1.2 Operating Cash Flow (CFO) > 0
        ocf = cf.loc[curr_idx, 'Operating Cash Flow'] if 'Operating Cash Flow' in cf.columns else 0
        score_cfo = 1 if ocf > 0 else 0
        
        # 1.3 Change in ROA (Delta ROA) > 0
        prior_net_income = ins.loc[prior_idx, 'Net Income'] if 'Net Income' in ins.columns else 0
        prior_avg_assets = bs.loc[prior_idx, 'Total Assets'] # Simplified, ideally avg of prior and prior-1
        prior_roa = prior_net_income / prior_avg_assets if prior_avg_assets else 0
        score_delta_roa = 1 if roa > prior_roa else 0
        
        # 1.4 Accrual (CFO > Net Income)
        score_accrual = 1 if ocf > net_income else 0
        
        # --- 2. Leverage, Liquidity, Source of Funds (3 points) ---
        # 2.1 Change in Leverage (Long-term Debt / Average Assets) < 0 (Debt Decreased)
        lt_debt_curr = bs.loc[curr_idx, 'Long Term Debt'] if 'Long Term Debt' in bs.columns else 0
        lt_debt_prior = bs.loc[prior_idx, 'Long Term Debt'] if 'Long Term Debt' in bs.columns else 0
        leverage_curr = lt_debt_curr / avg_assets if avg_assets else 0
        leverage_prior = lt_debt_prior / prior_avg_assets if prior_avg_assets else 0
        score_leverage = 1 if leverage_curr < leverage_prior else 0
        
        # 2.2 Change in Current Ratio (Current Assets / Current Liab) > 0
        curr_assets_curr = bs.loc[curr_idx, 'Current Assets'] if 'Current Assets' in bs.columns else 0
        curr_liab_curr = bs.loc[curr_idx, 'Current Liabilities'] if 'Current Liabilities' in bs.columns else 0
        curr_ratio_curr = curr_assets_curr / curr_liab_curr if curr_liab_curr else 0
        
        curr_assets_prior = bs.loc[prior_idx, 'Current Assets'] if 'Current Assets' in bs.columns else 0
        curr_liab_prior = bs.loc[prior_idx, 'Current Liabilities'] if 'Current Liabilities' in bs.columns else 0
        curr_ratio_prior = curr_assets_prior / curr_liab_prior if curr_liab_prior else 0
        
        score_liquid = 1 if curr_ratio_curr > curr_ratio_prior else 0
        
        # 2.3 No New Shares (Dilution)
        shares_curr = bs.loc[curr_idx, 'Ordinary Shares Number'] if 'Ordinary Shares Number' in bs.columns else 0
        shares_prior = bs.loc[prior_idx, 'Ordinary Shares Number'] if 'Ordinary Shares Number' in bs.columns else 0
        # If shares count <= previous year (or minimal change), score 1
        score_shares = 1 if shares_curr <= shares_prior * 1.01 else 0 
        
        # --- 3. Operating Efficiency (2 points) ---
        # 3.1 Change in Gross Margin > 0
        gross_profit_curr = ins.loc[curr_idx, 'Gross Profit'] if 'Gross Profit' in ins.columns else 0
        revenue_curr = ins.loc[curr_idx, 'Total Revenue'] if 'Total Revenue' in ins.columns else 0
        gm_curr = gross_profit_curr / revenue_curr if revenue_curr else 0
        
        gross_profit_prior = ins.loc[prior_idx, 'Gross Profit'] if 'Gross Profit' in ins.columns else 0
        revenue_prior = ins.loc[prior_idx, 'Total Revenue'] if 'Total Revenue' in ins.columns else 0
        gm_prior = gross_profit_prior / revenue_prior if revenue_prior else 0
        
        score_gm = 1 if gm_curr > gm_prior else 0
        
        # 3.2 Change in Asset Turnover (Revenue / Avg Assets) > 0
        asset_turn_curr = revenue_curr / avg_assets if avg_assets else 0
        asset_turn_prior = revenue_prior / prior_avg_assets if prior_avg_assets else 0
        score_asset_turn = 1 if asset_turn_curr > asset_turn_prior else 0
        
        total_score = (score_roa + score_cfo + score_delta_roa + score_accrual +
                       score_leverage + score_liquid + score_shares +
                       score_gm + score_asset_turn)
                       
        details = {
            'ROA > 0': score_roa,
            'CFO > 0': score_cfo,
            'Delta ROA > 0': score_delta_roa,
            'CFO > Net Income': score_accrual,
            'Debt Decreased': score_leverage,
            'Current Ratio Increased': score_liquid,
            'No New Shares': score_shares,
            'Gross Margin Increased': score_gm,
            'Asset Turnover Increased': score_asset_turn,
            'Total Score': total_score
        }
        
        return total_score, details
        
    except Exception as e:
        print(f"Error calculating F-Score for {symbol}: {e}")
        return None, str(e)

def get_valuation_history(symbol):
    """
    Fetches historical price and basic EPS to plot Valuation Bands (P/E Lines).
    """
    try:
        ticker = yf.Ticker(symbol)
        
        # Get 5Y History Price
        hist_price = ticker.history(period="5y")
        if hist_price.empty:
            return None
            
        # Get Annual EPS from Financials
        fin = ticker.financials.T.sort_index()
        if 'Basic EPS' not in fin.columns:
            # Try to calculate manually if missing: Net Income / Share Issued
            if 'Net Income' in fin.columns and 'Share Issued' in ticker.balance_sheet.T.columns:
                # Approximate...
                pass
            return None # Cannot plot without EPS
            
        eps_series = fin['Basic EPS']
        
        # We need to map EPS to dates to plot lines
        # Simple approach: Create a dataframe with daily index, forward fill EPS
        
        df_bands = pd.DataFrame(index=hist_price.index)
        df_bands['Price'] = hist_price['Close']
        
        # Forward fill EPS
        # Convert EPS year index (Timestamp) to match price index
        eps_aligned = pd.Series(index=hist_price.index, dtype=float)
        
        for date, eps_val in eps_series.items():
            # Find closest date in hist_price or just set it
            try:
                # yfinance financials index is usually YYYY-MM-DD
                ts = pd.Timestamp(date)
                if ts in df_bands.index:
                    eps_aligned.loc[ts] = eps_val
                else:
                    # Find nearest index
                    idx_loc = df_bands.index.get_indexer([ts], method='nearest')
                    if idx_loc[0] != -1:
                        eps_aligned.iloc[idx_loc[0]] = eps_val
            except:
                continue
                
        # Forward fill the EPS (assuming EPS stays constant until next report)
        # Note: This is a simplification. Ideally use TTM EPS.
        # But for "Bands", Annual EPS is often used for stable lines.
        eps_filled = eps_aligned.ffill().bfill() # Fill forward, then backward for start
        
        df_bands['PE_10'] = eps_filled * 10
        df_bands['PE_15'] = eps_filled * 15
        df_bands['PE_20'] = eps_filled * 20
        
        return df_bands
        
    except Exception as e:
        print(f"Error fetching valuation history for {symbol}: {e}")
        return None

def get_red_flags(symbol):
    """
    Checks for financial red flags:
    1. Accounts Receivable growing faster than Sales
    2. Inventory growing faster than Sales
    """
    try:
        ticker = yf.Ticker(symbol)
        
        # We need Income Statement (Sales) and Balance Sheet (AR, Inventory)
        ins = ticker.financials.T.sort_index()
        bs = ticker.balance_sheet.T.sort_index()
        
        if len(ins) < 2 or len(bs) < 2:
            return None # Not enough data
            
        # Get last 2 years
        curr_idx = ins.index[-1]
        prior_idx = ins.index[-2]
        
        flags = []
        
        # --- Data Prep ---
        sales_curr = ins.loc[curr_idx, 'Total Revenue'] if 'Total Revenue' in ins.columns else 0
        sales_prior = ins.loc[prior_idx, 'Total Revenue'] if 'Total Revenue' in ins.columns else 0
        
        ar_curr = bs.loc[curr_idx, 'Accounts Receivable'] if 'Accounts Receivable' in bs.columns else (bs.loc[curr_idx, 'Receivables'] if 'Receivables' in bs.columns else 0)
        ar_prior = bs.loc[prior_idx, 'Accounts Receivable'] if 'Accounts Receivable' in bs.columns else (bs.loc[prior_idx, 'Receivables'] if 'Receivables' in bs.columns else 0)
        
        inv_curr = bs.loc[curr_idx, 'Inventory'] if 'Inventory' in bs.columns else 0
        inv_prior = bs.loc[prior_idx, 'Inventory'] if 'Inventory' in bs.columns else 0
        
        # --- Calculations ---
        # Sales Growth
        sales_growth = (sales_curr - sales_prior) / sales_prior if sales_prior > 0 else 0
        
        # 1. AR Growth vs Sales Growth
        if ar_prior > 0:
            ar_growth = (ar_curr - ar_prior) / ar_prior
            if ar_growth > sales_growth + 0.10: # Threshold: AR grows 10% faster than sales
                flags.append({
                    'type': 'AR vs Sales',
                    'msg': f"Warning: Accounts Receivable grew {ar_growth*100:.1f}%, faster than Sales {sales_growth*100:.1f}%",
                    'severity': 'high'
                })
                
        # 2. Inventory Growth vs Sales Growth
        if inv_prior > 0:
            inv_growth = (inv_curr - inv_prior) / inv_prior
            if inv_growth > sales_growth + 0.10:
                flags.append({
                    'type': 'Inventory vs Sales',
                    'msg': f"Warning: Inventory grew {inv_growth*100:.1f}%, faster than Sales {sales_growth*100:.1f}%",
                    'severity': 'medium'
                })
                
        return flags
        
    except Exception as e:
        print(f"Error checking red flags for {symbol}: {e}")
        return []
