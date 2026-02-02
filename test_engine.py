import data_engine
import pandas as pd

def test_engine():
    print("Fetching data (subset)...")
    # Test with a small subset to save time
    subset = ["PTT.BK", "ADVANC.BK", "SCB.BK"] 
    df = data_engine.get_stock_data(subset)
    
    print("\nColumns:", df.columns.tolist())
    print("\nFirst few rows:")
    print(df[['Symbol', 'Price', 'Dividend Rate', 'ROE', 'Earnings Yield']])
    
    print("\nCalculating Magic Formula Rank...")
    ranked_df = data_engine.calculate_magic_formula_rank(df)
    print(ranked_df[['Symbol', 'MF_Rank', 'Combined_Rank', 'ROE', 'Earnings Yield']])
    
    print("\nTesting DDM Calculation...")
    # Test DDM function directly
    price = 100
    div = 5
    g = 0.03
    k = 0.10
    intrinsic = data_engine.calculate_ddm(price, div, g, k)
    expected = (5 * 1.03) / (0.10 - 0.03) # 5.15 / 0.07 = 73.57
    print(f"DDM(P=100, D=5, G=3%, K=10%) = {intrinsic:.2f} (Expected ~73.57)")

if __name__ == "__main__":
    test_engine()
