# ==================================================
# ElderEase - 香港長者服務資源查詢工具 (完全體)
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
st.set_page_config(page_title="ElderEase | 樂齡導航", page_icon="🧓", layout="wide")

st.markdown("""
    <style>
    #MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}
    .stApp { background-color: #F4F6F9; font-family: 'Helvetica Neue', sans-serif; }
    div[data-testid="stMetric"] { background-color: #FFFFFF; border-radius: 12px; padding: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); border-left: 5px solid #2E86AB; }
    section[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E0E0E0; padding-top: 2rem; }
    .info-box { background-color: #FFFFFF; border-radius: 10px; padding: 15px; margin-bottom: 15px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); border-left: 4px solid #2E86AB;}
    .distance-text { color: #E67E22; font-weight: bold; font-size: 1.1em; }
    .vacancy-text { color: #27AE60; font-weight: bold; font-size: 1.1em; }
    </style>
""", unsafe_allow_html=True)

st.title("🧓 ElderEase 智慧樂齡導航平台")
st.markdown("### 讓照顧資源不再錯配，讓愛不再受郵區限制")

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
except Exception as e:
    st.error(f"❌ 無法載入本地數據: {e}")
    st.stop()

try:
    vacancy_df = load_vacancy_data()
    st.caption("✅ 已串接社署即時暫托空缺數據 API")
except Exception as e:
    vacancy_df = None
    st.warning(f"⚠️ 無法載入暫托數據: {e}")

def calculate_distance(lat1, lon1, lat2, lon2):
    if pd.isna(lat1) or pd.isna(lon1) or pd.isna(lat2) or pd.isna(lon2): return None
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * (2 * math.atan2(math.sqrt(a), math.sqrt(1-a)))

# ==================================================
# 3. 側邊欄 (定位、篩選)
# ==================================================
st.sidebar.markdown("### 🌟 關於 ElderEase")
st.sidebar.info("我們打破數據壁壘，讓家屬、社工與政策制定者能用最直觀的方式，看見香港長者服務的資源錯配。")
st.sidebar.markdown("---")

st.sidebar.header("📍 服務區域定位")
# 預設選擇深水埗，但也保留「全部」選項
districts = ["全部"] + df["District"].tolist()
default_index = districts.index('Sham Shui Po') if 'Sham Shui Po' in districts else 0
selected_district = st.sidebar.selectbox("選擇區域", districts, index=default_index)

st.sidebar.markdown("---")
st.sidebar.markdown("### ⚙️ 進階篩選")
min_vacancy = st.sidebar.slider("最少空缺名額", 1, 20, 1)
org_keyword = st.sidebar.text_input("搜尋機構名稱（如：東華）", "")

st.sidebar.markdown("---")
st.sidebar.markdown("### 📍 距離計算")
landmarks = {"不計算距離": None, "中環": (22.2819, 114.1582), "深水埗": (22.3307, 114.1622), "沙田": (22.3771, 114.1974)}
selected_landmark = st.sidebar.selectbox("選擇參考地標", list(landmarks.keys()))

base_lat, base_lon = None, None
if selected_landmark == "不計算距離":
    user_address = st.sidebar.text_input("或輸入地址（按 Enter 定位）", "")
    if user_address:
        try:
            res = requests.get(f"https://www.map.gov.hk/gs/api/v1.0.0/locationSearch?q={user_address}", timeout=5).json()
            if res:
                transformer = Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)
                base_lon, base_lat = transformer.transform(float(res[0]['x']), float(res[0]['y']))
                st.sidebar.success(f"✅ 定位：{res[0]['nameZH']}")
        except: st.sidebar.error("⚠️ 定位失敗，請重試")
else:
    base_lat, base_lon = landmarks[selected_landmark]

# ==================================================
# 4. 頂部指標卡
# ==================================================
col1, col2, col3, col4 = st.columns(4)
col1.metric("🏛️ 全港服務點總數", int(df["Total_Service_Points"].sum()))
col2.metric("✅ 公營服務點", int(df["Public_Total_Points"].sum()))
col3.metric("🏢 私營安老院", int(df["Private_Nursing_Homes"].sum()))
col4.metric("📊 平均空缺率", f"{df['Vacancy_Rate'].mean():.1f}%")
st.divider()

# ==================================================
# 5. 數據展示區 (原本的表格)
# ==================================================
if selected_district == "全部":
    display_df = df
    st.subheader("📊 18區服務分佈總覽")
else:
    display_df = df[df["District"] == selected_district]
    st.subheader(f"📊 {selected_district} 的服務數據")

st.dataframe(display_df, use_container_width=True)

# ==================================================
# 6. 暫托名單展示區
# ==================================================
if vacancy_df is not None:
    if selected_district != "全部":
        st.subheader(f"📍 {selected_district} 有空缺的暫托中心")
        
        district_vacancy = vacancy_df[
            (vacancy_df["District"].str.strip().str.upper() == selected_district.upper()) &
            (vacancy_df["No. of Vacancy"] >= min_vacancy)
        ]
        if org_keyword:
            district_vacancy = district_vacancy[district_vacancy["Name of DE/DCU"].str.contains(org_keyword, case=False, na=False)]

        if len(district_vacancy) > 0:
            if base_lat and base_lon and 'Latitude' in district_vacancy.columns:
                district_vacancy = district_vacancy.copy()
                district_vacancy['Distance'] = district_vacancy.apply(lambda row: calculate_distance(base_lat, base_lon, row['Latitude'], row['Longitude']), axis=1)
                district_vacancy = district_vacancy.sort_values(by='Distance', na_position='last')

            st.success(f"🎉 找到 {len(district_vacancy)} 間中心符合條件 (空缺 ≥ {min_vacancy})")
            
        for _, row in district_vacancy.iterrows():
            # 1. 安全獲取距離
            dist_text = f"🚗 距離：{row['Distance']:.1f} 公里" if 'Distance' in row and pd.notna(row['Distance']) else ""
            
            # 2. 安全獲取電話號碼，並去除中間的空格 (避免無法撥打)
            phone = "未提供"
            for col in row.index:
                if 'tel' in col.lower():
                    if pd.notna(row[col]):
                        phone = str(row[col]).replace(" ", "").split('/')[0].strip()
                    break
            
            # 3. 用 Streamlit 原生組件畫卡片 (保證不破版)
            with st.container():
                st.markdown(f"""
                <div style="background-color: #FFFFFF; border-radius: 10px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); border-left: 5px solid #2E86AB; margin-bottom: 10px;">
                    <h3 style="margin-top: 0; color: #2E86AB;">🏥 {row['Name of DE/DCU']}</h3>
                    <p style="color: #555; font-size: 1.05em;">📍 {row['Address']}</p>
                </div>
                """, unsafe_allow_html=True)
                
                # 用 Columns 把距離、空缺、電話分開排
                c1, c2, c3 = st.columns([2, 2, 1])
                with c1:
                    if dist_text:
                        st.info(dist_text)
                with c2:
                    st.success(f"🟢 空缺名額：{row['No. of Vacancy']} 個 (總名額 {row['No. of Place']})")
                with c3:
                    if phone != "未提供":
                        st.link_button(f"📞 {phone}", f"tel:{phone}", use_container_width=True)
                    else:
                        st.button("無電話", disabled=True, use_container_width=True)
            
            st.write("") # 加點空白，讓卡片之間有呼吸空間
    else:
        st.info("💡 請在左側選擇一個具體的『服務區域』（例如：深水埗），以查看該區的暫托空缺名單。")

st.divider()

# ==================================================
# 7. 圖表與雷達圖 (原本的圖表加回來)
# ==================================================
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("🏛️ 公營 vs 私營服務點")
    fig1 = px.bar(display_df, x="District", y=["Public_Total_Points", "Private_Nursing_Homes"],
                  title="各區長者服務點分佈", barmode="group",
                  labels={"value": "服務點數", "variable": "服務類型"},
                  color_discrete_map={"Public_Total_Points": "#2E86AB", "Private_Nursing_Homes": "#A23B2C"})
    fig1.update_layout(legend_title_text="")
    st.plotly_chart(fig1, use_container_width=True)

with col_right:
    if selected_district != "全部":
        st.subheader("🎯 區域資源健康度 (雷達圖)")
        data_row = df[df["District"] == selected_district].iloc[0]
        categories = ['公營服務點', '私營服務點', '暫托空缺率', '服務多樣性', '資源平衡度']
        radar_values = [min(data_row['Public_Total_Points'] * 5, 100), min(data_row['Private_Nursing_Homes'] * 5, 100), data_row['Vacancy_Rate'], 60, 40]
        
        # 準備資料：把第一個點加在最後面，讓圖形完美閉合
        r_vals = [min(data_row['Public_Total_Points'] * 5, 100), min(data_row['Private_Nursing_Homes'] * 5, 100), data_row['Vacancy_Rate'], 60, 40]
        theta_vals = ['公營服務點', '私營服務點', '暫托空缺率', '服務多樣性', '資源平衡度']
        
        # 閉合圖形
        r_vals.append(r_vals[0])
        theta_vals.append(theta_vals[0])

        fig_radar = go.Figure()
        fig_radar.add_trace(go.Scatterpolar(
            r=r_vals, 
            theta=theta_vals, 
            fill='toself', # 填滿顏色
            fillcolor='rgba(46, 134, 171, 0.3)', # 半透明淡藍色
            line=dict(color='#2E86AB', width=3), # 藍色粗外線
            name=selected_district
        ))
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100], showticklabels=False)), 
            showlegend=False, height=350, margin=dict(t=40, b=40, l=40, r=40)
        )
        st.plotly_chart(fig_radar, use_container_width=True)
    else:
        if "Vacancy_Rate" in display_df.columns:
            st.subheader("📈 暫託服務空缺率")
            fig2 = px.bar(display_df, x="District", y="Vacancy_Rate",
                          title="各區暫託服務空缺率", color="Vacancy_Rate",
                          color_continuous_scale=["#2E86AB", "yellow", "#A23B2C"])
            st.plotly_chart(fig2, use_container_width=True)

# 熱力圖
st.subheader("🔥 服務分佈熱力圖")
heatmap_data = df.set_index("District")[["Public_Day_Care_Centres", "Public_Support_Teams", "Private_Nursing_Homes"]]
heatmap_data.columns = ["公營日間", "公營支援", "私營安老"]
fig3 = px.imshow(heatmap_data.T, text_auto=True, title="各區長者服務熱力圖 (顏色越深 = 服務越多)",
                 labels={"x": "區域", "y": "服務類型", "color": "服務點數"}, color_continuous_scale="Blues")
fig3.update_layout(height=500)
st.plotly_chart(fig3, use_container_width=True)

# ==================================================
# 8. 互動式地圖
# ==================================================
st.subheader("🗺️ 服務設施地理分佈")
if "Latitude" in df.columns and "Longitude" in df.columns and df["Latitude"].notna().any():
    fig4 = px.scatter_map(df, lat="Latitude", lon="Longitude", size="Total_Service_Points",
                          color="Vacancy_Rate" if "Vacancy_Rate" in df.columns else None,
                          hover_name="District", hover_data={"Total_Service_Points": True, "Public_Total_Points": True, "Private_Nursing_Homes": True},
                          title="各區長者服務分佈 (點越大 = 服務越多)",
                          map_style="carto-positron", zoom=10, center={"lat": 22.35, "lon": 114.15},
                          color_continuous_scale=["#2E86AB", "yellow", "#A23B2C"] if "Vacancy_Rate" in df.columns else None)
    fig4.update_layout(height=600)
    st.plotly_chart(fig4, use_container_width=True)
else:
    st.info("💡 地圖需要經緯度數據，請確保數據包含 Latitude 和 Longitude 列")

st.divider()
st.caption("🧓 ElderEase | 跨學科樂齡科技方案 | 本工具使用香港政府開放數據構建")
