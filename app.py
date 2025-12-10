import streamlit as st
from neo4j import GraphDatabase
import pandas as pd
import plotly.express as px
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from streamlit_agraph import agraph, Node, Edge, Config

# --- 1. Konfigurasi Database ---
URI = "neo4j+s://4a91cab0.databases.neo4j.io"
AUTH = ("neo4j", "jrd0pu8cC761yP7JckxDy8pE9breiznLED57K2DQh6E")


@st.cache_resource
def get_driver():
    return GraphDatabase.driver(URI, auth=AUTH)


def run_query(query, params=None):
    driver = get_driver()
    with driver.session() as session:
        result = session.run(query, params)
        return [record.data() for record in result]


# --- 2. UI Layout & Styling ---
st.set_page_config(page_title="Amazon Fine Food Graph",
                   layout="wide", page_icon="🍔")

# Inisialisasi Session State untuk menyimpan pilihan Top 10
if 'selected_product_id' not in st.session_state:
    st.session_state['selected_product_id'] = None

# --- CUSTOM CSS (Rahasia Tampilan Rapi) ---
st.markdown("""
<style>
    /* Styling untuk Container Utama */
    .main-header {
        text-align: center;
        color: #FF9900;
        margin-bottom: 10px;
    }

    /* Styling Card Produk */
    div.product-card {
        background-color: #262730;
        border: 1px solid #41444C;
        padding: 20px;
        border-radius: 12px;
        margin-bottom: 10px; /* Dikurangi sedikit agar dekat dengan tombol */
        text-align: center;
        height: 200px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        transition: transform 0.2s;
    }

    div.product-card:hover {
        border-color: #FF9900;
        transform: scale(1.02);
    }

    .card-title {
        font-size: 14px;
        font-weight: 600;
        color: #FAFAFA;
        margin-bottom: 10px;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
    }

    .card-metric {
        font-size: 28px;
        font-weight: bold;
        color: #FF9900;
    }

    .card-sub {
        font-size: 12px;
        color: #A0A0A0;
    }

    .score-badge {
        background-color: #00CC96;
        color: white;
        padding: 4px 10px;
        border-radius: 15px;
        font-size: 12px;
        font-weight: bold;
        display: inline-block;
        margin-top: 5px;
    }

    /* Tombol Streamlit agar pas lebar penuh */
    div.stButton > button {
        width: 100%;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.image(
        "https://upload.wikimedia.org/wikipedia/commons/a/a9/Amazon_logo.svg", width=150)

    st.markdown("### 🎯 Tujuan Analisis")
    st.info("Pilih apa yang ingin Anda cari dari data review.")

    # 1. Mode Analisis
    analysis_mode = st.radio(
        "Saya ingin melihat:",
        ["🔍 Semua Data (Overview)", "❤️ Testimoni Terbaik (Positif)",
         "⚠️ Keluhan Pelanggan (Negatif)"],
        index=0
    )

    st.markdown("---")

    # 2. Filter Kualitas
    st.markdown("### 🛠️ Pengaturan Data")
    high_quality_only = st.toggle(
        "Hanya tampilkan prediksi AI yang 'Sangat Yakin'", value=True)

    min_confidence = 0.85 if high_quality_only else 0.0

    # 3. Kepadatan Data
    data_density = st.select_slider(
        "Kepadatan Visualisasi Graph:",
        options=["Ringkas (Cepat)", "Sedang", "Detail (Berat)"],
        value="Sedang"
    )

    limit_map = {"Ringkas (Cepat)": 15, "Sedang": 30, "Detail (Berat)": 60}
    limit_nodes = limit_map[data_density]

    st.markdown("---")
    st.caption(f"Config: Conf > {min_confidence} | Max {limit_nodes} Nodes")

# Header Utama
st.markdown("<h1 class='main-header'>🍔 Amazon Fine Food Knowledge Graph</h1>",
            unsafe_allow_html=True)
st.markdown("<p style='text-align: center;'>Analisis sentimen berbasis relasi data Graph</p>",
            unsafe_allow_html=True)
st.divider()

# --- 3. Bagian Top 10 (Updated: Bisa Diklik) ---
st.subheader("🏆 Top 10 Produk (Weighted Score)")

# UPDATE QUERY: Menambahkan p.id AS ProductID agar bisa diambil saat diklik
top_5_query = """
MATCH ()-[r:REVIEWED]->()
WITH avg(CASE WHEN r.sentiment = 'Positive' THEN 1.0 ELSE 0.0 END) AS Global_Avg

MATCH ()-[r:REVIEWED]->(p:Product)
WITH p, Global_Avg,
     count(r) AS v,
     avg(CASE WHEN r.sentiment = 'Positive' THEN 1.0 ELSE 0.0 END) AS R

WITH p, v, R, 50 AS m, Global_Avg

RETURN p.id AS ProductID,
       p.ProductName AS ProductName,
       ( (v * R) + (m * Global_Avg) ) / (v + m) AS Weighted_Score,
       v AS Total_Review
ORDER BY Weighted_Score DESC
LIMIT 10
"""

try:
    results = run_query(top_5_query)

    if results:
        # Loop per 5 item
        for i in range(0, len(results), 5):
            cols = st.columns(5)
            batch = results[i:i+5]

            for idx, item in enumerate(batch):
                with cols[idx]:
                    name = str(
                        item['ProductName']) if item['ProductName'] else "Unknown Product"
                    reviews = item['Total_Review']
                    score = item['Weighted_Score']
                    pid = item['ProductID']  # Ambil ID untuk tombol

                    # HTML Card
                    st.markdown(f"""
                    <div class="product-card">
                        <div class="card-title" title="{name}">{name}</div>
                        <div>
                            <div class="card-metric">{reviews}</div>
                            <div class="card-sub">Reviews</div>
                        </div>
                        <div>
                            <span class="score-badge">Score: {score:.3f}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    # TAMBAHAN: Tombol Aksi
                    if st.button("📊 Lihat Statistik", key=f"btn_{pid}"):
                        # Simpan ID ke Session
                        st.session_state['selected_product_id'] = pid
                        st.rerun()  # Refresh halaman agar bawah update

    else:
        st.warning("Data tidak ditemukan.")

except Exception as e:
    st.error(f"Error pada Query: {e}")

st.divider()

# --- 4. Search & Deep Dive Analysis ---
st.subheader("🔍 Deep Dive Analysis")

col_search_1, col_search_2 = st.columns([2, 1])
with col_search_1:
    search_term = st.text_input(
        "Cari Produk (Nama atau ID):", placeholder="Contoh: Chips, Coffee, atau B001E4KFG0")

# Logic Pemilihan Produk:
# Prioritas 1: Jika user sedang Search manual.
# Prioritas 2: Jika user baru saja klik tombol Top 10 (ambil dari session state).
selected_product_id = None

if search_term:
    # Query ringan
    search_query = """
    MATCH (p:Product)
    WHERE toLower(p.ProductName) CONTAINS toLower($term)
    RETURN p.id AS id, p.ProductName AS title
    LIMIT 20
    """

    search_results = run_query(search_query, {'term': search_term})

    if search_results:
        options = {
            f"{item['title'][:50]}... ({item['id']})": item['id'] for item in search_results}
        st.info(f"Ditemukan {len(search_results)} produk yang cocok.")

        selected_label = st.selectbox(
            "Pilih Produk untuk Dianalisis:", list(options.keys()))
        selected_product_id = options[selected_label]

        # Update session state agar sinkron
        st.session_state['selected_product_id'] = selected_product_id
    else:
        st.warning("Produk tidak ditemukan. Coba kata kunci lain.")
else:
    # Jika tidak search manual, cek apakah ada data dari klik Top 10
    if st.session_state['selected_product_id']:
        selected_product_id = st.session_state['selected_product_id']

# TAHAP 2: Tampilkan Detail
if selected_product_id:

    # Base Query
    base_query = """
    MATCH (u:User)-[r:REVIEWED]->(p:Product)
    WHERE p.id = $pid
    """

    if analysis_mode == "⚠️ Keluhan Pelanggan (Negatif)":
        base_query += " AND r.sentiment = 'Negative' "
    elif analysis_mode == "❤️ Testimoni Terbaik (Positif)":
        base_query += " AND r.sentiment = 'Positive' "

    final_query = base_query + """
    RETURN p.id AS ProductID, p.ProductName AS ProductName,
           r.sentiment AS Sentiment, r.confidence_level AS Confidence,
           r.cleanedText AS ReviewText, u.id AS UserID
    LIMIT $limit
    """

    with st.spinner('Sedang menganalisis detail produk...'):
        data = run_query(final_query, {
            'pid': selected_product_id,
            'min_conf': min_confidence,
            'limit': 100
        })

    if data:
        df = pd.DataFrame(data)

        # Fix Data Type agar tidak error saat .mean()
        df['Confidence'] = pd.to_numeric(
            df['Confidence'], errors='coerce').fillna(0.0)

        product_name = df['ProductName'].iloc[0]

        st.markdown(
            f"## 📦 Analisis: <span style='color:#FF9900'>{product_name}</span>", unsafe_allow_html=True)

        if analysis_mode == "⚠️ Keluhan Pelanggan (Negatif)":
            st.error(f"Fokus: Keluhan Pelanggan ({len(df)} data)")
        elif analysis_mode == "❤️ Testimoni Terbaik (Positif)":
            st.success(f"Fokus: Testimoni Positif ({len(df)} data)")

        tab1, tab2, tab3 = st.tabs(
            ["📊 Statistik", "🕸️ Network Graph", "☁️ Word Cloud"])

        # TAB 1: Statistik
        with tab1:
            col1, col2 = st.columns([1, 2])
            with col1:
                st.markdown("#### Ringkasan")
                positive_count = len(df[df['Sentiment'] == 'Positive'])
                total_count = len(df)
                pos_ratio = (positive_count / total_count) * \
                    100 if total_count > 0 else 0

                # Menghitung Rata-rata (Fix untuk screenshot error)
                avg_confidence = df['Confidence'].mean() * 100

                st.metric("Total Sample Review", f"{total_count}")
                st.metric("Sentimen Positif", f"{pos_ratio:.1f}%")
                st.metric("Confidence Level", f"{avg_confidence:.1f}%")

            with col2:
                fig = px.pie(df, names='Sentiment', title='Proporsi Sentimen', hole=0.4,
                             color='Sentiment',
                             color_discrete_map={'Positive': '#00CC96', 'Negative': '#EF553B', 'Neutral': '#AB63FA'})
                st.plotly_chart(fig, use_container_width=True)

            with st.expander("📄 Lihat Data Mentah Review"):
                st.dataframe(
                    df[['UserID', 'Sentiment', 'Confidence', 'ReviewText']], use_container_width=True)

        # TAB 2: Graph
        with tab2:
            st.info(
                f"Visualisasi interaktif relasi User ke Produk (Max {limit_nodes} nodes)")
            nodes = []
            edges = []
            nodes.append(Node(id="CENTER", label=str(df['ProductName'].iloc[0])[:10] + "..",
                         size=30, shape="diamond", color="#FF9900"))

            subset_df = df.head(limit_nodes)
            for _, row in subset_df.iterrows():
                edge_color = "#00CC96" if row['Sentiment'] == "Positive" else "#EF553B"
                nodes.append(
                    Node(id=row['UserID'], label=f"User\n{row['UserID'][:5]}..", size=10, shape="dot", color="#FAFAFA"))
                edges.append(
                    Edge(source=row['UserID'], target="CENTER", color=edge_color))

            config = Config(width="100%", height=500, directed=True,
                            nodeHighlightBehavior=True, highlightColor="#F7A7A6", collapsible=False)

            agraph(nodes=nodes, edges=edges, config=config)

        # TAB 3: Word Cloud
        with tab3:
            count_positive = len(df[df['Sentiment'] == 'Positive'])
            count_negative = len(df[df['Sentiment'] == 'Negative'])
            if count_negative == 0:
                st.success("Review Positif")
                pos_text = " ".join(
                    df[df['Sentiment'] == 'Positive']['ReviewText'].astype(str))
                if len(pos_text) > 5:
                    wc = WordCloud(
                        width=600, height=300, background_color='black', colormap='Greens').generate(pos_text)
                    plt.figure(figsize=(5, 4), facecolor='k')
                    plt.imshow(wc, interpolation='bilinear')
                    plt.axis('off')
                    st.pyplot(plt)
                else:
                    st.caption("Data kata positif tidak cukup.")
            if count_positive == 0:
                st.error("Review Negatif")
                neg_text = " ".join(
                    df[df['Sentiment'] == 'Negative']['ReviewText'].astype(str))
                if len(neg_text) > 5:
                    wc = WordCloud(
                        width=600, height=300, background_color='black', colormap='Reds').generate(neg_text)
                    plt.figure(figsize=(5, 4), facecolor='k')
                    plt.imshow(wc, interpolation='bilinear')
                    plt.axis('off')
                    st.pyplot(plt)
                else:
                    st.caption("Data kata negatif tidak cukup.")
            elif count_positive > 0 and count_negative > 0:
                c1, c2 = st.columns(2)
                with c1:
                    st.success("Review Positif")
                    pos_text = " ".join(
                        df[df['Sentiment'] == 'Positive']['ReviewText'].astype(str))
                    if len(pos_text) > 5:
                        wc = WordCloud(
                            width=400, height=300, background_color='black', colormap='Greens').generate(pos_text)
                        plt.figure(figsize=(5, 4), facecolor='k')
                        plt.imshow(wc, interpolation='bilinear')
                        plt.axis('off')
                        st.pyplot(plt)
                    else:
                        st.caption("Data kata positif tidak cukup.")

                with c2:
                    st.error("Review Negatif")
                    neg_text = " ".join(
                        df[df['Sentiment'] == 'Negative']['ReviewText'].astype(str))
                    if len(neg_text) > 5:
                        wc = WordCloud(
                            width=400, height=300, background_color='black', colormap='Reds').generate(neg_text)
                        plt.figure(figsize=(5, 4), facecolor='k')
                        plt.imshow(wc, interpolation='bilinear')
                        plt.axis('off')
                        st.pyplot(plt)
                    else:
                        st.caption("Data kata negatif tidak cukup.")
    else:
        st.warning(
            "Tidak ada review detail yang ditemukan untuk produk ini dengan filter saat ini.")

elif not search_term and not selected_product_id:
    st.info("👈 Silakan cari produk atau klik tombol 'Lihat Statistik' pada Top Produk di atas.")

st.markdown("---")
st.caption("© 2025 Kelompok 4 - Final Project RSBP")
