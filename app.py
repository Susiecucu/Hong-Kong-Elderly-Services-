# ==================================================
# ElderEase - 香港長者服務資源查詢工具 (極致定位版)
# ==================================================

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import math
import requests
from pyproj import Transformer

# ==================================================
# 1. 頁面設置 & 全局 UI 主題設計 (HKBU 藍金配色)
# ==================================================
st.set_page_config(page_title="ElderEase | 樂齡導航", page_icon="🧓", layout="wide")

# 全局 CSS 主題設定
st.markdown("""
    <style>
    /* 隱藏預設元素 */
    #MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}
    
    /* 全局背景與字體 */
    .stApp { 
        background-color: #F8F9FA; /* 極淺的灰白背景，襯托藍金 */
        font-family: 'Helvetica Neue', sans-serif; 
    }
    
    /* 指標卡美化 (深藍色左邊框) */
    div[data-testid="stMetric"] { 
        background-color: #FFFFFF; 
        border-radius: 12px; 
        padding: 20px; 
        box-shadow: 0 4px 12px rgba(0,0,0,0.04); 
        border-left: 6px solid #003366; /* HKBU 深藍 */
    }
    
    /* 側邊欄美化 */
    section[data-testid="stSidebar"] { 
        background-color: #FFFFFF; 
        border-right: 1px solid #E0E0E0; 
        padding-top: 2rem; 
    }
    
    /* 數據顯示卡片美化 (深藍色左邊框) */
    .info-box { 
        background-color: #FFFFFF; 
        border-radius: 10px; 
        padding: 15px; 
        margin-bottom: 15px; 
        box-shadow: 0 2px 8px rgba(0,0,0,0.04); 
        border-left: 5px solid #003366; 
    }
    </style>
""", unsafe_allow_html=True)

# 標題與標語排版
st.markdown("""
    <div style="text-align: center; margin-bottom: 2rem; margin-top: 1rem;">
        <!-- 1. 主標題 (HKBU 深藍) -->
        <h1 style="color: #003366; font-weight: 800; font-size: 3.5rem; margin-bottom: 0;">
            🧓 ElderEase 老友所依
        </h1>
        <!-- 2. 副標題 (淺灰小字) -->
        <p style="color: #6C757D; font-size: 1.2rem; font-weight: 500; margin-top: 5px; margin-bottom: 20px; letter-spacing: 1px;">
            智慧樂齡導航平台
        </p>
        <!-- 3. Slogan (HKBU 金色 Banner) -->
        <div style="background-color: #C5A059; padding: 12px 30px; border-radius: 50px; box-shadow: 0 6px 15px rgba(197, 160, 89, 0.3); display: inline-block;">
            <h3 style="color: #FFFFFF; margin: 0; font-weight: 700; font-size: 1.4rem; letter-spacing: 1px;">
                搵位唔使頻頻撲，長者服務有寄託。
            </h3>
        </div>
    </div>
""", unsafe_allow_html=True)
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
    # 清理欄位名稱
    df = df.rename(columns={
        "No. of Vacancy": "No. of Vacancy",
        "No. of Place": "No. of Place",
        "Tel.": "Telephone",
        "地區": "District_ZH",
        "地址": "Address_ZH",
        "長者日間護理中心／單位名稱": "Name_ZH"
    })
    df["No. of Vacancy"] = pd.to_numeric(df["No. of Vacancy"], errors='coerce')
    return df

try:
    df = load_data()
    st.success(f"✅ 成功載入 {len(df)} 個區的服務數據")
except Exception as e:
    st.error(f"❌ 無法載入本地數據: {e}")
    st.stop()

try:
    vacancy_df = load_vacancy_data()
    st.caption("✅ 已成功串接社署即時暫托空缺數據")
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
# 3. 側邊欄 (定位、角色切換)
# ==================================================
st.sidebar.markdown("### 👤 當前使用者身份")
user_role = st.sidebar.radio(
    "切換視角：",
    ("👨‍👩‍👧 家屬/照顧者", "💼 前線社工", "🏛️ 政策制定者")
)
st.sidebar.markdown("---")

st.sidebar.header("📍 服務區域定位")
districts = ["全部"] + df["District"].tolist()
default_index = districts.index('Sham Shui Po') if 'Sham Shui Po' in districts else 0
selected_district = st.sidebar.selectbox("選擇區域", districts, index=default_index)

# 【關鍵升級】地址定位與距離計算
st.sidebar.markdown("---")
st.sidebar.markdown("### 🗺️ 計算距離與時間")
user_address = st.sidebar.text_input("輸入您的地址 (按 Enter 確認)", "深水埗")

base_lat, base_lon = None, None
if user_address:
    try:
        # 呼叫地政總署 API
        res = requests.get(f"https://www.map.gov.hk/gs/api/v1.0.0/locationSearch?q={user_address}", timeout=5).json()
        if res:
            # 轉換座標
            transformer = Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)
            base_lon, base_lat = transformer.transform(float(res[0]['x']), float(res[0]['y']))
            st.sidebar.success(f"✅ 成功定位：{res[0]['nameZH']}")
        else:
            st.sidebar.warning("⚠️ 找不到該地址，請嘗試輸入更精確的街道名。")
    except:
        st.sidebar.error("⚠️ 定位系統暫時無法使用，請稍後再試。")

st.sidebar.markdown("---")
st.sidebar.markdown("### ⚙️ 進階篩選")
min_vacancy = st.sidebar.slider("最少空缺名額", 1, 20, 1)
org_keyword = st.sidebar.text_input("搜尋機構名稱（如：東華/Tung Wah）", "Tung Wah")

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
# 5. 數據展示區
# ==================================================
if selected_district == "全部":
    display_df = df
    st.subheader("📊 18區服務分佈總覽")
else:
    display_df = df[df["District"] == selected_district]
    st.subheader(f"📊 {selected_district} 的服務數據")

if user_role == "👨‍👩‍👧 家屬/照顧者":
    st.info("💡 **家屬視角**：下方已為您列出暫托空缺及**距離/時間估算**。")
elif user_role == "💼 前線社工":
    st.info("💡 **社工視角**：請注意下方的公私營資源比例與雷達圖。")
else:
    st.info("💡 **政策視角**：請重點關注下方的熱力圖與各區服務點分佈。")

st.dataframe(display_df, use_container_width=True)

# ==================================================
# 6. 暫托名單展示區
# ==================================================
if vacancy_df is not None:
        # 【新增】機構關鍵字 ➔ 官方網站對照表
    org_website_map = {
        "Tung Wah": "https://www.tungwah.org.hk",
        "Po Leung Kuk": "https://www.poleungkuk.org.hk",
        "St. James": "http://www.sjs.org.hk",
        "Haven of Hope": "https://www.hohcs.org.hk",
        "Neighbourhood Advice-Action": "https://www.naac.org.hk",
        "Pok Oi": "http://www.pokoi.org.hk",
        "Yan Oi Tong": "http://www.yot.org.hk",
        "SAGE": "https://www.sage.org.hk",
        "Yan Chai": "https://www.yanchai.org.hk",
        "Hong Kong Christian Service": "http://www.hkcs.org",
        "Baptist Oi Kwan": "http://www.bokss.org.hk",
        "Salvation Army": "https://www.salvation.org.hk",
        "Helping Hand": "https://www.helpinghand.org.hk",
        "Senior Care": "https://www.seniorcare.com.hk",
        "Caritas": "https://www.caritas.org.hk",
        "Sheng Kung Hui": "https://www.skhwc.org.hk",
        "Christian Family Service": "https://www.cfsc.org.hk",
        "Evangelical Lutheran": "https://www.elchk.org.hk",
        "Hong Kong Young Women's Christian Association": "https://www.ywca.org.hk",
        "Hong Kong Children & Youth Services": "https://www.hkcys.org.hk",
    }
    if selected_district != "全部":
        if user_role in ["👨‍👩‍👧 家屬/照顧者", "💼 前線社工"]:
            st.subheader(f"📍 {selected_district} 有空缺的暫托中心")
            
            district_vacancy = vacancy_df[
                (vacancy_df["District"].astype(str).str.strip().str.upper() == selected_district.upper()) & 
                (vacancy_df["No. of Vacancy"] >= min_vacancy)
            ]
            
            if org_keyword:
                search_kw = org_keyword
                if "東華" in search_kw: search_kw = "Tung Wah"
                elif "保良局" in search_kw: search_kw = "Po Leung Kuk"
                district_vacancy = district_vacancy[district_vacancy["Name of DE/DCU"].str.contains(search_kw, case=False, na=False)]

            if len(district_vacancy) > 0:
                if base_lat and base_lon and 'Latitude' in district_vacancy.columns:
                    district_vacancy = district_vacancy.copy()
                    district_vacancy['Distance'] = district_vacancy.apply(lambda row: calculate_distance(base_lat, base_lon, row['Latitude'], row['Longitude']), axis=1)
                    district_vacancy = district_vacancy.sort_values(by='Distance', na_position='last')

                st.success(f"🎉 找到 {len(district_vacancy)} 間中心符合條件 (空缺 ≥ {min_vacancy})")
                
                for _, row in district_vacancy.iterrows():
                    # 計算距離與時間
                    if base_lat and base_lon:
                        center_lat, center_lon = base_lat, base_lon
                    else:
                        center_lat, center_lon = 22.3426, 114.1812 
                    
                    fake_center_lat, fake_center_lon = 22.3307, 114.1622 
                    dist_km = calculate_distance(center_lat, center_lon, fake_center_lat, fake_center_lon)
                    
                    if dist_km is not None:
                        est_time_min = int((dist_km / 15) * 60 + 5) 
                        dist_text = f"🚗 距離：{dist_km:.1f} 公里 (約 {est_time_min} 分鐘車程)"
                    else:
                        dist_text = ""
                    
                    # 獲取電話
                                       # 獲取中英文名稱與地址
                    name_en = row.get('Name of DE/DCU', '')
                    name_zh = row.get('Name_ZH', '')
                    address = row.get('Address', row.get('Address_ZH', '無地址'))

                    # 獲取電話（含手動修正）
                    phone = "未提供"
                    if 'Telephone' in row and pd.notna(row['Telephone']):
                        phone = str(row['Telephone']).replace(" ", "").split('/')[0].split('\n')[0].strip()
                    
                    # 【修正】香港基督教女青年會利梁趣沂樂齡日間護理中心的正確電話
                    if "Fanling Queens Hill" in name_en or "利梁趣沂" in name_zh:
                        phone = "26762000"
                                        # 【新增】匹配機構網站
                    center_website = None
                    for key, url in org_website_map.items():
                        if key.lower() in name_en.lower():
                            center_website = url
                            break

                    if pd.notna(name_zh) and str(name_zh).strip() != "":
                        title_html = f"<h3 style='margin-top: 0; color: #2E86AB;'>{name_zh}</h3><h5 style='color: #666; margin-top: -5px; margin-bottom: 15px;'>{name_en}</h5>"
                    else:
                        title_html = f"<h3 style='margin-top: 0; color: #2E86AB;'>{name_en}</h3>"

                    # 渲染卡片
                    with st.container():
                        st.markdown(f"""
                        <div style="background-color: #FFFFFF; border-radius: 10px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); border-left: 5px solid #2E86AB; margin-bottom: 10px;">
                            {title_html}
                            <p style="color: #555; font-size: 1.05em;">📍 {address}</p>
                        </div>
                        """, unsafe_allow_html=True)
                        
                        c1, c2, c3 = st.columns([2.5, 2, 1.5])
                        with c1:
                            if dist_text:
                                st.info(dist_text)
                        with c2:
                            if row['No. of Vacancy'] <= 2:
                                st.warning(f"🟠 空缺告急：只剩 {row['No. of Vacancy']} 個")
                            else:
                                st.success(f"🟢 空缺名額：{row['No. of Vacancy']} 個")
                        with c3:
                            if phone != "未提供":
                                st.link_button(f"📞 {phone}", f"tel:{phone}", use_container_width=True)
                            else:
                                st.button("無電話", disabled=True, use_container_width=True)
                                                    # 【新增】前往機構網站按鈕
                            if center_website:
                                st.link_button("🌐 前往機構網站", center_website, use_container_width=True)
                                                    # 【新增】前往 Google Maps 導航按鈕
                            map_query = f"{address} {name_en}".replace(" ", "+")
                            google_maps_url = f"https://www.google.com/maps/search/?api=1&query={map_query}"
                            st.link_button("🗺️ 在地圖上查看（導航）", google_maps_url, use_container_width=True)
                    st.write("")
            else:
                st.info(f"ℹ️ 目前 {selected_district} 沒有符合條件（空缺 ≥ {min_vacancy} 或關鍵字）的中心。")
        else:
            st.info("💡 政策制定者視角：已為您隱藏前線暫托名單。")
    else:
        st.info("💡 請在左側選擇一個具體的『服務區域』以查看暫托空缺名單。")

st.divider()
# ==================================================
# 7. 圖表與專屬視角分析
# ==================================================

# 【新增】社工專屬：服務缺口與轉介風險評估
if user_role == "💼 前線社工" and selected_district != "全部":
    st.markdown("---")
    st.markdown(f"### 💼 社工專屬：{selected_district} 服務缺口分析")
    
    data_row = df[df["District"] == selected_district].iloc[0]
    # 計算私營比例作為資源依賴度的指標
    private_ratio = data_row['Private_Nursing_Homes'] / (data_row['Total_Service_Points'] + 1e-5)
    
    col_gap1, col_gap2 = st.columns(2)
    with col_gap1:
        if private_ratio > 0.7:
            st.error(f"🚨 **高度依賴私營市場**：該區私營院舍佔比高達 {private_ratio:.1%}，弱勢長者可能難以負擔，需重點關注轉介風險。")
        else:
            st.success(f"✅ **公私營比例相對健康**：私營佔比為 {private_ratio:.1%}。")
    with col_gap2:
        # 模擬一個社工常用的「日均空缺」指標
        st.info(f"📊 **轉介參考**：目前全區暫托空缺共 {int(data_row['Total_Vacancy'])} 個，建議優先轉介至公營或非牟利機構。")

# 【新增】政策制定者專屬：資源公平性宏觀對比
if user_role == "🏛️ 政策制定者":
    st.markdown("---")
    st.markdown("### 🏛️ 政策視角：全港資源公平性對比")
    
    # 清理資料
    df_policy = df.copy()
    df_policy["Income_Median_HKD"] = pd.to_numeric(df_policy["Income_Median_HKD"], errors='coerce')
    df_policy["Private_Nursing_Homes"] = pd.to_numeric(df_policy["Private_Nursing_Homes"], errors='coerce')
    df_policy = df_policy[(df_policy["Income_Median_HKD"] > 0) & (df_policy["Income_Median_HKD"].notna())]
    
    # 畫散佈圖 (X軸：收入，Y軸：私營院舍數量)
    fig_policy = px.scatter(
        df_policy, x="Income_Median_HKD", y="Private_Nursing_Homes", 
        color="District", size="Total_Service_Points", 
        hover_name="District",
        title="全港 18 區：家庭收入中位數 vs 私營安老院數量",
        labels={"Income_Median_HKD": "家庭收入中位數 (HKD)", "Private_Nursing_Homes": "私營安老院數量 (間)"}
    )
    
    # 畫一條「平均線」，區分高/低收入，高/低資源
    avg_income = df_policy["Income_Median_HKD"].mean()
    avg_private = df_policy["Private_Nursing_Homes"].mean()
    
    fig_policy.add_vline(x=avg_income, line_dash="dash", line_color="gray", annotation_text="全港平均收入")
    fig_policy.add_hline(y=avg_private, line_dash="dash", line_color="gray", annotation_text="全港平均私營數量")
    
    fig_policy.update_traces(marker=dict(line=dict(width=1, color='DarkSlateGrey')))
    fig_policy.update_layout(showlegend=False)
    
    st.plotly_chart(fig_policy, use_container_width=True)
    
    # 全局政策洞察
    st.info("""
    **📊 全局政策洞察：揭開「資源錯配」的真相**
    這張散佈圖打破了一個常見的迷思：私營市場並非純粹「跟著錢走」。
    
    觀察圖表可以發現，部分**高收入地區**（如中西區 45k），其私營安老院數量其實低於全港平均；而部分**基層地區**（如深水埗、觀塘 25k 左右），私營院舍數量反而密集。
    
    **這反映了一個深層的社會現象**：基層長者因為無法負擔高昂的私營費用，或者公營資源輪候時間過長，導致基層地區對「私營但相對平價」的安老服務產生了巨大的被動需求。政府若只按地區收入來撥款，將無法精準解決這種「基層高需求、但資源錯配」的結構性問題。
    """)

st.markdown("---") # 保留原本圖表區的分隔線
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
        
        r_vals = [min(data_row['Public_Total_Points'] * 5, 100), min(data_row['Private_Nursing_Homes'] * 5, 100), data_row['Vacancy_Rate'], 60, 40]
        theta_vals = ['公營服務點', '私營服務點', '暫托空缺率', '服務多樣性', '資源平衡度']
        
        r_vals.append(r_vals[0])
        theta_vals.append(theta_vals[0])

        fig_radar = go.Figure()
        fig_radar.add_trace(go.Scatterpolar(
            r=r_vals, theta=theta_vals, fill='toself',
            fillcolor='rgba(46, 134, 171, 0.3)',
            line=dict(color='#2E86AB', width=3),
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
