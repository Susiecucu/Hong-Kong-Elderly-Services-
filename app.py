# ==================================================
# ElderEase - 香港長者服務資源查詢工具 (終極完全版)
# 運行: streamlit run app.py
# ==================================================

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import math
import requests
from pyproj import Transformer

# ==================================================
# 1. 頁面設置 & 高級 UI 美化
# ==================================================
st.set_page_config(
    page_title="ElderEase | 香港長者服務資源導航",
    page_icon="🧓",
    layout="wide"
)

# 全局 CSS 美化
st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .stApp { background-color: #F4F6F9; font-family: 'Helvetica Neue', sans-serif; }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF; border-radius: 12px; padding: 20px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05); border-left: 5px solid #2E86AB;
    }
    section[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E0E0E0; padding-top: 2rem; }
    h1 { background: -webkit-linear-gradient(45deg, #2E86AB, #A23B2C); -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-weight: 800; }
    </style>
""", unsafe_allow_html=True)

st.title("🧓 ElderEase 智慧樂齡導航平台")
st.markdown("### 讓照顧資源不再錯配，讓愛不再受郵區限制")
st.caption("資料來源: DATA.GOV.HK & SWD & 地政總署 | 系統版本: Prototype v1.0")


# ==================================================
# 2. 數據加載
# ==================================================
@st.cache_data
def load_data():
    return pd.read_csv("service_vs_income_summary_with_coords.csv")

@st.cache_data
def load_vacancy_data():
    url = "https://www.swd.gov.hk/datagovhk/elderly/Vacancy-Position-of-DPDRSE.csv"
    df = pd.read_csv(url, encoding='utf-16', sep='\t')
    df.columns = df.columns.str.strip()
    df["No. of Vacancy"] = pd.to_numeric(df["No. of Vacancy"], errors='coerce')
    df["No. of Place"] = pd.to_numeric(df["No. of Place"], errors='coerce')
    return df

try:
    df = load_data()
    st.success(f"✅ 成功載入 {len(df)} 個區的社經與服務數據")
except FileNotFoundError:
    st.error("❌ 找不到數據文件，請先運行主程式生成 CSV 文件")
    st.stop()

try:
    vacancy_df = load_vacancy_data()
    st.caption("✅ 已串接社署即時暫托空缺數據 API")
except Exception as e:
    vacancy_df = None
    st.warning(f"⚠️ 無法載入暫托數據: {e}")

# 計算距離的函數 (Haversine formula)
def calculate_distance(lat1, lon1, lat2, lon2):
    if pd.isna(lat1) or pd.isna(lon1) or pd.isna(lat2) or pd.isna(lon2):
        return None
    R = 6371  # 地球半徑（公里）
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


# ==================================================
# 3. 側邊欄 (定位、篩選、產品簡介)
# ==================================================
st.sidebar.markdown("### 🌟 關於 ElderEase")
st.sidebar.info("我們打破數據壁壘，讓家屬、社工與政策制定者能用最直觀的方式，看見香港長者服務的資源錯配。")
st.sidebar.markdown("---")

# 3.1 選擇區域
st.sidebar.header("📍 服務區域定位")
districts = ["全部"] + df["District"].tolist()
selected_district = st.sidebar.selectbox("選擇區域", districts)

# 3.2 進階篩選
st.sidebar.markdown("---")
st.sidebar.markdown("### ⚙️ 進階篩選")
min_vacancy = st.sidebar.slider("最少空缺名額", 1, 20, 1)
org_keyword = st.sidebar.text_input("搜尋機構名稱（如：東華）", "")

# 3.3 距離計算 (真實地址定位 + HK80 轉 WGS84)
st.sidebar.markdown("---")
st.sidebar.markdown("### 📍 距離計算")

landmarks = {
    "不計算距離": None,
    "中環 (Central)": (22.2819, 114.1582),
    "深水埗 (Sham Shui Po)": (22.3307, 114.1622),
    "沙田 (Sha Tin)": (22.3771, 114.1974),
    "觀塘 (Kwun Tong)": (22.3122, 114.2258),
}
selected_landmark = st.sidebar.selectbox("選擇參考地標", list(landmarks.keys()))

base_lat, base_lon = None, None

if selected_landmark == "不計算距離":
    st.sidebar.caption("或輸入您的住址（例如：深水埗 元州街）：")
    user_address = st.sidebar.text_input("輸入地址", "")

    if user_address:
        with st.sidebar.spinner("正在透過地政總署 API 定位..."):
            try:
                # 正確的 API URL
                geo_url = f"https://www.map.gov.hk/gs/api/v1.0.0/locationSearch?q={user_address}"
                response = requests.get(geo_url, timeout=8)
                response.raise_for_status()  # 若 HTTP 錯誤就拋出異常
                geo_data = response.json()

                if geo_data and len(geo_data) > 0:
                    result = geo_data[0]
                    x_hk80 = float(result['x'])
                    y_hk80 = float(result['y'])

                    # 將 HK80 坐標轉換為 WGS84 經緯度
                    transformer = Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)
                    lon_wgs84, lat_wgs84 = transformer.transform(x_hk80, y_hk80)

                    base_lat, base_lon = lat_wgs84, lon_wgs84
                    st.sidebar.success(f"✅ 定位成功：{result['nameZH']}")
                    st.sidebar.caption(f"（{result['districtZH']}）")
                else:
                    st.sidebar.error("❌ 找不到該地址，請嘗試其他關鍵字。")
            except requests.exceptions.Timeout:
                st.sidebar.error("⚠️ API 請求逾時，請檢查網路連線。")
            except Exception as e:
                st.sidebar.error(f"⚠️ 定位失敗：{e}")
else:
    base_lat, base_lon = landmarks[selected_landmark]


# ==================================================
# 4. 頂部指標卡
# ==================================================
col1, col2, col3, col4 = st.columns(4)
total_services = df["Total_Service_Points"].sum()
total_public = df["Public_Total_Points"].sum()
total_private = df["Private_Nursing_Homes"].sum()
avg_vacancy = df["Vacancy_Rate"].mean() if "Vacancy_Rate" in df.columns else 0

col1.metric("🏛️ 全港服務點總數", int(total_services))
col2.metric("✅ 公營服務點", int(total_public))
col3.metric("🏢 私營安老院", int(total_private))
col4.metric("📊 平均空缺率", f"{avg_vacancy:.1f}%")

st.divider()


# ==================================================
# 5. 數據展示區
# ==================================================
if selected_district == "全部":
    display_df = df
    st.subheader("📊 18區服務分佈總覽")
else:
    display_df = df[df["District"] == selected_district]
    st.subheader(f"📊 {selected_district} 的服務數據")

st.dataframe(display_df, use_container_width=True)


# ==================================================
# 6. 暫托空缺名單 (卡片式 + 距離排序)
# ==================================================
if selected_district != "全部" and vacancy_df is not None:
    st.subheader(f"📍 {selected_district} 有空缺的暫托中心")

    try:
        # 過濾條件
        district_vacancy = vacancy_df[
            (vacancy_df["District"].str.strip().str.upper() == selected_district.upper()) &
            (vacancy_df["No. of Vacancy"] > 0)
        ]
        
        if org_keyword:
            district_vacancy = district_vacancy[district_vacancy["Name of DE/DCU"].str.contains(org_keyword, case=False, na=False)]
            
        district_vacancy = district_vacancy[district_vacancy["No. of Vacancy"] >= min_vacancy]

        if len(district_vacancy) > 0:
            # 如果選擇了計算距離，就計算並排序
            if base_lat and base_lon and 'Latitude' in district_vacancy.columns and 'Longitude' in district_vacancy.columns:
                district_vacancy = district_vacancy.copy()
                district_vacancy['Distance'] = district_vacancy.apply(
                    lambda row: calculate_distance(base_lat, base_lon, row['Latitude'], row['Longitude']), axis=1
                )
                district_vacancy = district_vacancy.sort_values(by='Distance', na_position='last')

            st.success(f"🎉 共有 {len(district_vacancy)} 間中心符合條件。")
            
            for index, row in district_vacancy.iterrows():
                with st.container():
                    colA, colB = st.columns([3, 1])
                    with colA:
                        st.markdown(f"**🏥 {row['Name of DE/DCU']}**")
                        st.caption(f"📍 地址：{row['Address']}")
                        if 'Distance' in row and pd.notna(row['Distance']):
                            st.markdown(f"🚗 距離：<span style='color:#2E86AB; font-weight:bold;'>{row['Distance']:.1f} 公里</span>", unsafe_allow_html=True)
                    with colB:
                        phone = str(row['Telephone']).split('/')[0].strip()
                        st.markdown(f"**📞 {phone}**")
                        st.link_button("📞 立即致電", f"tel:{phone}", use_container_width=True)
                    
                    st.markdown(
                        f"<div style='background-color: #E8F4F8; padding: 10px; border-radius: 5px; margin-top: 5px;'>"
                        f"🟢 <b>目前空缺：{row['No. of Vacancy']} 個</b> （總名額：{row['No. of Place']} 個）"
                        f"</div>", unsafe_allow_html=True
                    )
                    st.divider()
        else:
            st.info(f"ℹ️ 目前沒有符合篩選條件的暫托中心。")
    except Exception as e:
        st.warning(f"⚠️ 無法載入暫托數據: {e}")

st.divider()


# ==================================================
# 7. 圖表與雷達圖
# ==================================================
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("🏛️ 公營 vs 私營服務點")
    fig1 = px.bar(display_df, x="District", y=["Public_Total_Points", "Private_Nursing_Homes"],
                  title="各區長者服務點分佈", barmode="group",
                  color_discrete_map={"Public_Total_Points": "#2E86AB", "Private_Nursing_Homes": "#A23B2C"})
    st.plotly_chart(fig1, use_container_width=True)

with col_right:
    if selected_district != "全部":
        st.subheader("🎯 區域資源健康度 (雷達圖)")
        district_data = df[df["District"] == selected_district].iloc[0]
        categories = ['公營服務點', '私營服務點', '暫托空缺率', '服務多樣性', '資源平衡度']
        
        # 示意數值，可根據實際情況替換
        radar_values = [
            district_data['Public_Total_Points'] * 2, 
            district_data['Private_Nursing_Homes'] * 2,
            district_data['Vacancy_Rate'],
            60, 40
        ]
        
        fig_radar = go.Figure()
        fig_radar.add_trace(go.Scatterpolar(r=radar_values, theta=categories, fill='toself', name=selected_district, line_color='#2E86AB'))
        fig_radar.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])), showlegend=False, height=350)
        st.plotly_chart(fig_radar, use_container_width=True)

# 熱力圖
st.subheader("🔥 服務分佈熱力圖")
heatmap_data = df.set_index("District")[["Public_Day_Care_Centres", "Public_Support_Teams", "Private_Nursing_Homes"]]
heatmap_data.columns = ["公營日間", "公營支援", "私營安老"]
fig3 = px.imshow(heatmap_data.T, text_auto=True, title="各區長者服務熱力圖 (顏色越深 = 服務越多)", color_continuous_scale="Blues")
st.plotly_chart(fig3, use_container_width=True)


# ==================================================
# 8. 互動式地圖
# ==================================================
st.subheader("🗺️ 服務設施地理分佈")
if "Latitude" in df.columns and "Longitude" in df.columns and df["Latitude"].notna().any():
    fig4 = px.scatter_map(df, lat="Latitude", lon="Longitude", size="Total_Service_Points",
                          color="Vacancy_Rate" if "Vacancy_Rate" in df.columns else None,
                          hover_name="District", title="各區長者服務分佈 (點越大 = 服務越多)",
                          map_style="carto-positron", zoom=10, center={"lat": 22.35, "lon": 114.15})
    fig4.update_layout(height=500)
    st.plotly_chart(fig4, use_container_width=True)


# ==================================================
# 9. 底部聲明
# ==================================================
st.divider()
st.caption("🧓 ElderEase | 跨學科樂齡科技方案 | 本工具使用香港政府開放數據構建")
