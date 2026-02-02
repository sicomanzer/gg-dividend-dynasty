import streamlit as st
import pandas as pd
import data_engine
import os

st.set_page_config(page_title="SET100 Dividend Screener", layout="wide", page_icon="📈")

# --- Custom CSS for Light Theme & Styling ---
st.markdown("""
<style>
    .stApp {
        background-color: #ffffff;
        color: #31333F;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #d6d6d8;
    }
    .highlight {
        color: #009688;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# --- Header ---
st.title("📈 SET100 Dividend Screener")
st.markdown("### Magic Formula + DDM Valuation for Retirement Investing")
st.markdown("เครื่องมือคัดกรองหุ้นปันผลคุณภาพสูงจาก SET100 ผสานกลยุทธ์ Magic Formula และประเมินมูลค่าด้วย DDM")

# --- Sidebar: Controls ---
st.sidebar.header("⚙️ การตั้งค่า DDM (DDM Settings)")
st.sidebar.markdown("กำหนดค่าตัวแปรสำหรับการประเมินมูลค่าหุ้น")

global_k = st.sidebar.slider(
    "อัตราผลตอบแทนที่ต้องการ (K - Required Rate)", 
    min_value=5.0, max_value=20.0, value=10.0, step=0.5, format="%.1f%%"
)
global_k = global_k / 100.0

global_g = st.sidebar.slider(
    "อัตราการเติบโตของปันผล (G - Growth Rate)", 
    min_value=0.0, max_value=10.0, value=3.0, step=0.5, format="%.1f%%"
)
global_g = global_g / 100.0

if global_g >= global_k:
    st.sidebar.error("⚠️ Warning: G must be less than K (G < K)")

st.sidebar.divider()
st.sidebar.header("🔍 ตัวกรอง (Filters)")
min_div_yield = st.sidebar.slider("ขั้นต่ำ Dividend Yield (%)", 0.0, 10.0, 2.0, 0.5)
max_de_ratio = st.sidebar.slider("สูงสุด D/E Ratio (เท่า)", 0.5, 5.0, 2.0, 0.1)

st.sidebar.divider()
if st.sidebar.button("🔄 รีเฟรชข้อมูล (Refresh Data)"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()
st.sidebar.header("➕ เพิ่มหุ้น (Add Stocks)")

# Watchlist Persistence
WATCHLIST_FILE = "watchlist.txt"

def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
            return f.read()
    return ""

def save_watchlist(text):
    with open(WATCHLIST_FILE, "w", encoding="utf-8") as f:
        f.write(text)

default_tickers = load_watchlist()
custom_tickers = st.sidebar.text_area("ระบุชื่อหุ้น (คั่นด้วยจุลภาค ,)", value=default_tickers, placeholder="เช่น BJC, CPN, CRC")

if st.sidebar.button("💾 บันทึกรายชื่อหุ้น (Save Watchlist)"):
    save_watchlist(custom_tickers)
    st.sidebar.success("บันทึกเรียบร้อย! (Saved)")

# --- Data Loading ---
@st.cache_data(ttl=3600)
def load_data(symbols):
    with st.spinner('กำลังดึงข้อมูลหุ้น... (Fetching Data)'):
        df = data_engine.get_stock_data(symbols)
        df = data_engine.calculate_magic_formula_rank(df)
    return df

try:
    # Prepare Symbol List
    target_symbols = list(data_engine.SET100_SYMBOLS)
    
    if custom_tickers:
        # Process custom inputs
        extras = [s.strip().upper() for s in custom_tickers.split(',') if s.strip()]
        # Add .BK if missing
        extras = [s if s.endswith('.BK') else f"{s}.BK" for s in extras]
        # Merge unique
        for s in extras:
            if s not in target_symbols:
                target_symbols.append(s)

    df = load_data(target_symbols)
    
    if df.empty:
        st.error("ไม่สามารถดึงข้อมูลได้ กรุณาลองใหม่อีกครั้ง")
    else:
        # --- Filter Data ---
        # Yield is often stored as whole number e.g. 5.5 in Yahoo, but let's handle potential decimal 0.055
        # Based on check: PTT yield 6.33. So it is percentage.
        filtered_df = df[df['Dividend Yield'] * 100 >= min_div_yield] if df['Dividend Yield'].mean() < 1 else df[df['Dividend Yield'] >= min_div_yield]
        
        # Filter by D/E Ratio (Risk Management)
        if 'D/E (Ratio)' in df.columns:
            filtered_df = filtered_df[filtered_df['D/E (Ratio)'] <= max_de_ratio]

        # Determine if Yield is percentage or decimal for display
        is_yield_decimal = df['Dividend Yield'].mean() < 1
        
        # --- Calculate DDM for all rows ---
        def apply_ddm(row):
            # Dividend D
            d = row['Dividend Rate']
            if pd.isna(d) or d <= 0:
                # Try to estimate from yield if rate missing: P * Yield
                if row['Dividend Yield'] > 0:
                     d = row['Price'] * (row['Dividend Yield'] if is_yield_decimal else row['Dividend Yield']/100)
                else:
                    return 0
            
            # Growth G
            # Use global G for screening consistency
            g = global_g
            
            # Required Rate K
            k = global_k
            
            return data_engine.calculate_ddm(row['Price'], d, g, k)

        filtered_df['DDM_Value'] = filtered_df.apply(apply_ddm, axis=1)
        # Margin of Safety (MOS) % = (DDM - Price) / DDM
        # If DDM is 0 or negative, MOS is undefined or bad.
        filtered_df['MOS %'] = filtered_df.apply(lambda x: ((x['DDM_Value'] - x['Price']) / x['DDM_Value'] * 100) if x['DDM_Value'] > 0 else -999, axis=1)
        
        # --- Display Summary Metrics ---
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("หุ้นที่ผ่านเกณฑ์", f"{len(filtered_df)} ตัว")
        with col2:
            avg_yield = filtered_df['Dividend Yield'].mean()
            st.metric("Avg. Dividend Yield", f"{avg_yield:.2f}%" if not is_yield_decimal else f"{avg_yield*100:.2f}%")
        with col3:
            avg_mos = filtered_df[filtered_df['MOS %'] > -900]['MOS %'].mean() # Exclude invalid
            st.metric("Avg. MOS %", f"{avg_mos:.2f}%")
        with col4:
            top_pick = filtered_df.iloc[0]['Symbol'] if not filtered_df.empty else "-"
            st.metric("Top Rank (Magic Formula)", top_pick)

        # --- Main Table ---
        st.subheader("📋 ผลการคัดกรองหุ้น (Screening Results)")
        st.markdown("เรียงลำดับตาม **Magic Formula Rank** | เพิ่มเกณฑ์ **VI**: P/E, P/BV, D/E, MOS")
        
        # Format for display
        cols_to_show = [
            'MF_Rank', 'Symbol', 'Price', 'DDM_Value', 'Graham Num', 'MOS %', 
            'Dividend Rate', 'Dividend Yield', 
            'P/E', 'P/BV', 'D/E (Ratio)', 'ROE', 'Payout Ratio', 'Sector'
        ]
        # Filter only existing columns
        cols_to_show = [c for c in cols_to_show if c in filtered_df.columns]
        
        display_df = filtered_df[cols_to_show].copy()
        
        # Scale percentages for display (Streamlit format "%.2f%%" expects value 24.5 for 24.50%)
        # Dividend Yield: If it's decimal (e.g. 0.05), * 100. If it's percent (e.g. 5.0), keep it.
        if is_yield_decimal:
            display_df['Dividend Yield'] = display_df['Dividend Yield'] * 100
        
        # ROE: From yfinance is decimal (e.g. 0.24), need * 100
        if 'ROE' in display_df.columns:
            display_df['ROE'] = display_df['ROE'] * 100
        
        # Payout Ratio: From yfinance is decimal (e.g. 0.4), need * 100
        if 'Payout Ratio' in display_df.columns:
            display_df['Payout Ratio'] = display_df['Payout Ratio'] * 100
            
        # Earnings Yield: Calculated as ratio, need * 100
        if 'Earnings Yield' in display_df.columns:
            display_df['Earnings Yield'] = display_df['Earnings Yield'] * 100

        # Apply Styling
        def highlight_undervalued(row):
            # Price < DDM_Value => Green (Undervalued)
            # Create a list of default styles
            styles = ['' for _ in row.index]
            
            # Check if DDM_Value column exists and compare
            if 'DDM_Value' in row.index and 'Price' in row.index:
                try:
                    if float(row['Price']) < float(row['DDM_Value']):
                        # Find the index of DDM_Value column
                        ddm_idx = row.index.get_loc('DDM_Value')
                        styles[ddm_idx] = 'background-color: #d1e7dd; color: #0f5132'
                        
                        # Also highlight MOS % if it exists
                        if 'MOS %' in row.index:
                            mos_idx = row.index.get_loc('MOS %')
                            styles[mos_idx] = 'color: #0f5132; font-weight: bold'
                except (ValueError, TypeError):
                    pass
            
            # Highlight Graham Number
            if 'Graham Num' in row.index and 'Price' in row.index:
                try:
                    if float(row['Graham Num']) > float(row['Price']):
                         g_idx = row.index.get_loc('Graham Num')
                         styles[g_idx] = 'color: #0f5132; font-weight: bold'
                except:
                    pass

            return styles
        
        # Set index before styling so we style the visible columns
        # Note: We reset index to make sure column alignment works for apply
        # We DO NOT set index to MF_Rank here to avoid non-unique index error with Styler
        # Instead we hide index in dataframe and configure MF_Rank as a column
        styled_df = display_df.style.apply(highlight_undervalued, axis=1)
        
        st.dataframe(
            styled_df,
            column_config={
                "MF_Rank": st.column_config.NumberColumn("Rank", format="%d"),
                "Symbol": "Stock",
                "Price": st.column_config.NumberColumn("Price", format="%.2f"),
                "DDM_Value": st.column_config.NumberColumn("Intrinsic Value (DDM)", format="%.2f"),
                "Graham Num": st.column_config.NumberColumn("Graham Value", format="%.2f"),
                "MOS %": st.column_config.NumberColumn("Margin of Safety", format="%.1f%%"),
                "Dividend Rate": st.column_config.NumberColumn("Div (Baht)", format="%.2f"),
                "Dividend Yield": st.column_config.NumberColumn("Yield", format="%.2f%%"),
                "ROE": st.column_config.NumberColumn("ROE", format="%.2f%%"),
                "Payout Ratio": st.column_config.NumberColumn("Payout", format="%.2f%%"),
                "P/E": st.column_config.NumberColumn("P/E", format="%.2f"),
                "P/BV": st.column_config.NumberColumn("P/BV", format="%.2f"),
                "D/E (Ratio)": st.column_config.NumberColumn("D/E", format="%.2f"),
                "Sector": "Sector"
            },
            use_container_width=True,
            height=500,
            hide_index=True
        )

        # Download Button
        csv = display_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 ดาวน์โหลดผลลัพธ์เป็น CSV (Download Results)",
            data=csv,
            file_name='dividend_screening_results.csv',
            mime='text/csv',
        )

        # --- Portfolio Simulator ---
        st.divider()
        st.subheader("💼 Portfolio Simulator (จำลองพอร์ต)")
        
        selected_portfolio = st.multiselect(
            "เลือกหุ้นเข้าพอร์ต (Select Stocks)", 
            options=filtered_df['Symbol'].unique(),
            default=filtered_df['Symbol'].head(5).tolist() if not filtered_df.empty else None
        )
        
        if selected_portfolio:
            port_df = filtered_df[filtered_df['Symbol'].isin(selected_portfolio)]
            
            p_col1, p_col2, p_col3, p_col4 = st.columns(4)
            with p_col1:
                st.metric("จำนวนหุ้น", f"{len(port_df)}")
            with p_col2:
                # Average Yield (Simple Average for now)
                avg_port_yield = port_df['Dividend Yield'].mean()
                st.metric("Avg. Yield", f"{avg_port_yield:.2f}%" if not is_yield_decimal else f"{avg_port_yield*100:.2f}%")
            with p_col3:
                # Average MOS
                avg_port_mos = port_df[port_df['MOS %'] > -900]['MOS %'].mean()
                st.metric("Avg. MOS", f"{avg_port_mos:.2f}%")
            with p_col4:
                # Est. Annual Income (Assuming 100k per stock)
                investment_per_stock = 100000
                total_inv = len(port_df) * investment_per_stock
                est_income = (port_df['Dividend Yield'].mean() * (1 if is_yield_decimal else 0.01)) * total_inv
                st.metric("Est. Income (100k/stock)", f"฿{est_income:,.0f}/yr")
            
            st.dataframe(
                port_df[['Symbol', 'Price', 'Dividend Yield', 'MOS %', 'P/E', 'D/E (Ratio)']], 
                hide_index=True,
                column_config={
                    "Price": st.column_config.NumberColumn("Price", format="%.2f"),
                    "Dividend Yield": st.column_config.NumberColumn("Yield", format="%.2f%%"),
                    "MOS %": st.column_config.NumberColumn("MOS", format="%.2f%%"),
                    "P/E": st.column_config.NumberColumn("P/E", format="%.2f"),
                    "D/E (Ratio)": st.column_config.NumberColumn("D/E", format="%.2f"),
                }
            )

        # --- Detail Calculator Section ---
        st.divider()
        st.subheader("🧮 DDM Calculator (รายตัว)")
        
        selected_stock = st.selectbox("เลือกหุ้นเพื่อดูรายละเอียดและปรับค่าสมมติฐาน", filtered_df['Symbol'].unique())
        
        if selected_stock:
            stock_data = filtered_df[filtered_df['Symbol'] == selected_stock].iloc[0]
            
            # Fetch Deep Dive Data
            with st.spinner(f"Loading historical data for {selected_stock}..."):
                history = data_engine.get_historical_financials(selected_stock)
                
                # Fetch F-Score
                f_score_val, f_score_details = data_engine.get_piotroski_f_score(selected_stock)
                
                # Fetch Valuation Bands
                val_bands = data_engine.get_valuation_history(selected_stock)
                
                # Fetch Red Flags
                red_flags = data_engine.get_red_flags(selected_stock)
            
            # --- One-Page Summary Header ---
            st.markdown(f"### 📄 {selected_stock} Factsheet Summary")
            
            # Factsheet Snapshot Banner
            fs_col1, fs_col2, fs_col3 = st.columns(3)
            with fs_col1:
                st.metric("Magic Rank", f"#{stock_data['MF_Rank']:.0f}")
            with fs_col2:
                if f_score_val is not None:
                     st.metric("F-Score (Quality)", f"{f_score_val}/9", delta="Strong" if f_score_val >= 7 else "Weak" if f_score_val <= 4 else "Moderate")
                else:
                    st.metric("F-Score", "N/A")
            with fs_col3:
                # Use pre-calculated MOS from table or recalculate based on custom? 
                # Use table MOS for initial snapshot
                mos_table = stock_data.get('MOS %', -999)
                if mos_table > -900:
                    st.metric("MOS % (Table)", f"{mos_table:.1f}%", delta="Undervalued" if mos_table > 0 else "Overvalued")
                else:
                    st.metric("MOS %", "N/A")

            # Red Flags Alert (Top Priority)
            if red_flags:
                with st.expander("⚠️ Financial Red Flags Detected!", expanded=True):
                    for flag in red_flags:
                        st.error(f"**{flag['type']}**: {flag['msg']}")
            
            col_calc_1, col_calc_2 = st.columns([1, 2])
            
            with col_calc_1:
                st.info(f"**{selected_stock}**")
                current_price = stock_data['Price']
                current_div = stock_data['Dividend Rate']
                
                # Handling missing dividend rate
                if pd.isna(current_div) or current_div == 0:
                     if stock_data['Dividend Yield'] > 0:
                         current_div = current_price * (stock_data['Dividend Yield'] if is_yield_decimal else stock_data['Dividend Yield']/100)
                
                st.write(f"ราคาปัจจุบัน: **{current_price:,.2f}** บาท")
                st.write(f"ปันผลล่าสุด (D): **{current_div:,.2f}** บาท/ปี")
                
                st.markdown("---")
                
                # F-Score Display
                if f_score_val is not None:
                    score_color = "#4caf50" if f_score_val >= 7 else "#ff9800" if f_score_val >= 4 else "#f44336"
                    st.markdown(f"**Piotroski F-Score:** <span style='color:{score_color}; font-size: 1.2em; font-weight:bold'>{f_score_val}/9</span>", unsafe_allow_html=True)
                    with st.expander("ดูรายละเอียดคะแนน (Score Details)"):
                        if isinstance(f_score_details, dict):
                            for k, v in f_score_details.items():
                                icon = "✅" if v == 1 else "❌"
                                if k != 'Total Score':
                                    st.write(f"{icon} {k}")
                        else:
                            st.write(f_score_details)
                else:
                    st.warning("Cannot calculate F-Score (insufficient data)")
                
                st.markdown("---")
                
                # Sector Comparison
                st.markdown("**Sector Comparison**")
                sector = stock_data.get('Sector', 'Unknown')
                st.write(f"Sector: {sector}")
                
                if sector != 'Unknown' and not df.empty:
                    sector_df = df[df['Sector'] == sector]
                    if not sector_df.empty:
                        avg_pe_sector = sector_df['P/E'].median()
                        avg_pb_sector = sector_df['P/BV'].median()
                        avg_yield_sector = sector_df['Dividend Yield'].mean()
                        if is_yield_decimal: avg_yield_sector *= 100
                        
                        my_pe = stock_data.get('P/E', 0)
                        my_yield = stock_data.get('Dividend Yield', 0)
                        if is_yield_decimal: my_yield *= 100
                        
                        st.write(f"P/E: **{my_pe:.2f}** (Sec. {avg_pe_sector:.2f})")
                        st.write(f"Yield: **{my_yield:.2f}%** (Sec. {avg_yield_sector:.2f}%)")
                    else:
                        st.write(f"P/E: **{stock_data.get('P/E', 0):.2f}**")
                else:
                    st.write(f"P/E: **{stock_data.get('P/E', 0):.2f}**")
                    st.write(f"P/BV: **{stock_data.get('P/BV', 0):.2f}**")
                    st.write(f"D/E: **{stock_data.get('D/E (Ratio)', 0):.2f}**")
                
                # Determine Suggested G
                suggested_g_val = global_g * 100
                if history and history['cagr']:
                    # Cap suggested G between 0 and 15
                    cagr_pct = history['cagr'] * 100
                    suggested_g_val = max(0.0, min(15.0, cagr_pct))
                    st.success(f"💡 Hist. Growth: {cagr_pct:.1f}%")

                # Custom Inputs for this stock
                custom_g = st.slider(f"Growth (G) %", 0.0, 15.0, float(suggested_g_val), 0.5)
                custom_g = custom_g / 100.0
                
                custom_k = st.slider(f"Required (K) %", 5.0, 25.0, global_k * 100, 0.5)
                custom_k = custom_k / 100.0
                
            with col_calc_2:
                # Calculate Custom DDM
                if custom_k > custom_g:
                    intrinsic_val = data_engine.calculate_ddm(current_price, current_div, custom_g, custom_k)
                    
                    # Margin of Safety Calculation
                    mos_val = (intrinsic_val - current_price) / intrinsic_val * 100
                    
                    st.markdown(f"#### มูลค่าที่แท้จริง (Intrinsic Value):")
                    st.markdown(f"# <span style='color:#4caf50'>฿{intrinsic_val:,.2f}</span>", unsafe_allow_html=True)
                    
                    if mos_val > 0:
                        st.markdown(f"**Margin of Safety:** <span style='color:#4caf50'>{mos_val:.2f}%</span> (Undervalued)", unsafe_allow_html=True)
                    else:
                        st.markdown(f"**Margin of Safety:** <span style='color:#f44336'>{mos_val:.2f}%</span> (Overvalued)", unsafe_allow_html=True)
                        
                    st.markdown("---")
                    st.latex(r"P = \frac{D \times (1 + G)}{(K - G)}")
                    st.write(f"Calculation: {current_div:.2f} × (1 + {custom_g:.2f}) / ({custom_k:.2f} - {custom_g:.2f})")
                    
                    # --- Sensitivity Analysis Matrix ---
                    st.markdown("#### 🎯 Sensitivity Analysis (G vs K)")
                    st.caption("Intrinsic Value under different Growth (G) and Required Rate (K) scenarios")
                    
                    # Create ranges
                    g_range = [custom_g - 0.01, custom_g, custom_g + 0.01]
                    k_range = [custom_k - 0.01, custom_k, custom_k + 0.01]
                    
                    matrix_data = {}
                    for g_val in g_range:
                        col_name = f"G={g_val*100:.1f}%"
                        col_values = []
                        for k_val in k_range:
                            if k_val > g_val:
                                val = data_engine.calculate_ddm(current_price, current_div, g_val, k_val)
                                col_values.append(val)
                            else:
                                col_values.append(0) # Invalid
                        matrix_data[col_name] = col_values
                        
                    sensitivity_df = pd.DataFrame(matrix_data, index=[f"K={k*100:.1f}%" for k in k_range])
                    
                    # Highlight the center cell (Current Assumption)
                    def highlight_center(x):
                        df1 = pd.DataFrame('', index=x.index, columns=x.columns)
                        # The center is the 2nd row, 2nd column
                        df1.iloc[1, 1] = 'background-color: #d1e7dd; color: #0f5132; font-weight: bold'
                        return df1
                        
                    st.dataframe(
                        sensitivity_df.style.apply(highlight_center, axis=None).format("฿{:.2f}"),
                        use_container_width=True
                    )

                else:
                    st.error("Error: K must be greater than G")
                    


except Exception as e:
    st.error(f"An error occurred: {e}")
