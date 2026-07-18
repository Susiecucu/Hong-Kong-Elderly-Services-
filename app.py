# ==================================================
# 香港長者服務資源查詢工具 - Streamlit 網站
# 運行: streamlit run app.py
# ==================================================

import streamlit as st
import pandas as pd
import plotly.express as px

# 頁面設置
st.set_page_config(
    page_title="香港長者服務資源查詢",
    page_icon="🧓",
    layout="wide"
)

st.title("🧓 香港長者服務資源查詢")
st.markdown("### 你的區域，服務夠嗎？")
st.caption("資料來源: DATA.GOV.HK | 最後更新: 2026年7月")


# ==================================================
# 載入服務數據
# ==================================================
@st.cache_data
def load_data():
    csv_path = r"D:\Personal\Desktop\Susie\InnoTech\Hong_Kong_Elderly_Services\service_vs_income_summary_with_coords.csv"
    df = pd.read_csv(csv_path)
    return df


try:
    df = load_data()
    st.success(f"✅ 成功載入 {len(df)} 個區的數據")
except FileNotFoundError:
    st.error("❌ 找不到數據文件，請先運行主程式生成 CSV 文件")
    st.stop()


# ==================================================
# 載入暫托空缺數據
# ==================================================
@st.cache_data
def load_vacancy_data():
    url = "https://www.swd.gov.hk/datagovhk/elderly/Vacancy-Position-of-DPDRSE.csv"
    df = pd.read_csv(url, encoding='utf-16', sep='\t')
    df.columns = df.columns.str.strip()
    # 把空缺數和名額轉成數字
    df["No. of Vacancy"] = pd.to_numeric(df["No. of Vacancy"], errors='coerce')
    df["No. of Place"] = pd.to_numeric(df["No. of Place"], errors='coerce')
    return df


try:
    vacancy_df = load_vacancy_data()
    st.caption("✅ 已載入暫托中心數據")
except Exception as e:
    vacancy_df = None
    st.warning(f"⚠️ 無法載入暫托數據: {e}")

# ==================================================
# 側邊欄
# ==================================================
st.sidebar.header("🔍 篩選器")
districts = ["全部"] + df["District"].tolist()
selected_district = st.sidebar.selectbox("選擇區域", districts)

# ==================================================
# 頂部指標卡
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
# 按區域顯示數據
# ==================================================
if selected_district == "全部":
    display_df = df
    st.subheader("📊 18區服務分佈總覽")
else:
    display_df = df[df["District"] == selected_district]
    st.subheader(f"📊 {selected_district} 的服務數據")

st.dataframe(display_df, use_container_width=True)

# ==================================================
# 顯示該區有空缺的暫托中心名單
# ==================================================

if selected_district != "全部" and vacancy_df is not None:
    st.subheader(f"📍 {selected_district} 有空缺的暫托中心")

    try:
        # 過濾出該區且有空的中心（區名不區分大小寫）
        district_vacancy = vacancy_df[
            (vacancy_df["District"].str.strip().str.upper() == selected_district.upper()) &
            (vacancy_df["No. of Vacancy"] > 0)
            ]

        if len(district_vacancy) > 0:
            # 選取要顯示的欄位
            display_cols = [
                "Name of DE/DCU",
                "Address",
                "Telephone",
                "No. of Place",
                "No. of Vacancy"
            ]
            # 檢查欄位是否存在
            available_cols = [col for col in display_cols if col in district_vacancy.columns]
            st.dataframe(district_vacancy[available_cols], use_container_width=True)

            # 顯示統計
            total_vacancy = district_vacancy["No. of Vacancy"].sum()
            total_places = district_vacancy["No. of Place"].sum()
            st.caption(
                f"📊 {selected_district} 共有 {len(district_vacancy)} 間中心有空缺，總空缺名額: {total_vacancy} 個（總名額: {total_places} 個）")
        else:
            st.info(f"ℹ️ {selected_district} 目前所有暫托中心均滿額，暫無空缺")

    except Exception as e:
        st.warning(f"⚠️ 無法載入暫托數據: {e}")

st.divider()

# ==================================================
# 圖表行
# ==================================================
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("🏛️ 公營 vs 私營服務點")
    fig1 = px.bar(
        display_df,
        x="District",
        y=["Public_Total_Points", "Private_Nursing_Homes"],
        title="各區長者服務點分佈",
        barmode="group",
        labels={"value": "服務點數", "variable": "服務類型"},
        color_discrete_map={
            "Public_Total_Points": "#2E86AB",
            "Private_Nursing_Homes": "#A23B2C"
        }
    )
    fig1.update_layout(legend_title_text="")
    st.plotly_chart(fig1, use_container_width=True)

with col_right:
    if "Vacancy_Rate" in display_df.columns:
        st.subheader("📈 暫託服務空缺率")
        fig2 = px.bar(
            display_df,
            x="District",
            y="Vacancy_Rate",
            title="各區暫託服務空缺率 (紅=浪費，藍=短缺)",
            color="Vacancy_Rate",
            color_continuous_scale=["#2E86AB", "yellow", "#A23B2C"],
            labels={"Vacancy_Rate": "空缺率 (%)"}
        )
        st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ==================================================
# 熱力圖
# ==================================================
st.subheader("🔥 服務分佈熱力圖")
heatmap_data = df.set_index("District")[["Public_Day_Care_Centres", "Public_Support_Teams", "Private_Nursing_Homes"]]
heatmap_data.columns = ["公營日間", "公營支援", "私營安老"]

fig3 = px.imshow(
    heatmap_data.T,
    text_auto=True,
    title="各區長者服務熱力圖 (顏色越深 = 服務越多)",
    labels={"x": "區域", "y": "服務類型", "color": "服務點數"},
    color_continuous_scale="Blues"
)
fig3.update_layout(height=500)
st.plotly_chart(fig3, use_container_width=True)

st.divider()

# ==================================================
# 互動式地圖
# ==================================================
st.subheader("🗺️ 服務設施地理分佈")

if "Latitude" in df.columns and "Longitude" in df.columns and df["Latitude"].notna().any():
    fig4 = px.scatter_mapbox(
        df,
        lat="Latitude",
        lon="Longitude",
        size="Total_Service_Points",
        color="Vacancy_Rate" if "Vacancy_Rate" in df.columns else None,
        hover_name="District",
        hover_data={
            "Total_Service_Points": True,
            "Public_Total_Points": True,
            "Private_Nursing_Homes": True,
            "Vacancy_Rate": True if "Vacancy_Rate" in df.columns else False
        },
        title="各區長者服務分佈 (點越大 = 服務越多)",
        mapbox_style="open-street-map",
        zoom=10,
        center={"lat": 22.35, "lon": 114.15},
        height=600,
        color_continuous_scale=["#2E86AB", "yellow", "#A23B2C"] if "Vacancy_Rate" in df.columns else None
    )
    st.plotly_chart(fig4, use_container_width=True)
else:
    st.info("💡 地圖需要經緯度數據，請確保數據包含 Latitude 和 Longitude 列")

st.divider()

st.caption("🧓 本工具使用香港政府開放數據構建 | 參賽作品: HKICTA Open Data Challenge")