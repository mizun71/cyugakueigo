import streamlit as st
import asyncio
import edge_tts
import base64
import pandas as pd
import random

# 音声生成関数
async def get_voice_b64(text, voice, speed=1.0):
    rate = f"{int((speed - 1.0) * 100):+d}%"
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    data = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            data += chunk["data"]
    return base64.b64encode(data).decode()

# --- 1. 画面設定 ---
st.set_page_config(page_title="英語リスニング特訓", layout="wide")

# --- 2. セッション状態の初期化 ---
if "play_order" not in st.session_state: st.session_state.play_order = []
if "current_index" not in st.session_state: st.session_state.current_index = 0
if "show_jp" not in st.session_state: st.session_state.show_jp = False
if "checked_items" not in st.session_state: st.session_state.checked_items = set()
if "view_mode" not in st.session_state: st.session_state.view_mode = "study"
if "df" not in st.session_state: st.session_state.df = None  # データをここに保持

# --- 3. サイドバー設定 ---
st.sidebar.header("音声・表示設定")
v_en = st.sidebar.selectbox("英語の声", ["en-US-GuyNeural", "en-US-AvaNeural"])
sp_en = st.sidebar.select_slider("英語速度", options=[0.3, 0.5, 0.75, 1.0, 1.2, 1.5], value=1.0)
hide_text = st.sidebar.checkbox("英文を隠す", value=False)

st.sidebar.write("---")
# ボタンの反応を確実にするため、コールバック関数を使用せず直接書き換え
if st.sidebar.button("📖 学習画面に戻る", use_container_width=True):
    st.session_state.view_mode = "study"
    st.rerun()

if st.sidebar.button("✅ チェック済英文一覧", use_container_width=True):
    st.session_state.view_mode = "list"
    st.rerun()

# --- 4. ファイル読み込み処理 ---
# 一覧画面に切り替わってもファイル選択が消えないよう、一度読み込んだらsession_stateに保存する
uploaded_file = st.file_uploader("Excelファイルをアップロード", type=["xlsx", "csv"])

if uploaded_file is not None:
    # 新しいファイルがアップロードされたらデータを更新
    df_temp = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
    st.session_state.df = df_temp
    st.session_state.col_en = "英語の文章" if "英語の文章" in df_temp.columns else df_temp.columns[1]
    st.session_state.col_jp = "和訳" if "和訳" in df_temp.columns else df_temp.columns[2]

# データがsession_stateに存在する場合のみ表示を開始
if st.session_state.df is not None:
    df = st.session_state.df
    col_en = st.session_state.col_en
    col_jp = st.session_state.col_jp

    # --- A. チェック済一覧画面 ---
    if st.session_state.view_mode == "list":
        st.header("✅ チェック済み（完了）リスト")
        
        if not st.session_state.checked_items:
            st.info("チェックされた文章はありません。")
        else:
            for idx in sorted(list(st.session_state.checked_items)):
                c1, c2 = st.columns([0.8, 0.2])
                with c1:
                    st.write(f"**{df.iloc[idx][col_en]}**")
                    st.caption(df.iloc[idx][col_jp])
                with c2:
                    if st.button("戻す", key=f"restore_{idx}"):
                        st.session_state.checked_items.remove(idx)
                        st.rerun()
                st.divider()

    # --- B. メイン学習画面 ---
    else:
        c_m1, c_m2 = st.columns(2)
        with c_m1:
            if st.button("🔄 順番に開始（未完了のみ）", use_container_width=True):
                st.session_state.play_order = [i for i in range(len(df)) if i not in st.session_state.checked_items]
                st.session_state.current_index = 0
                st.session_state.show_jp = False
                st.rerun()
        with c_m2:
            if st.button("🔀 ランダムに開始（未完了のみ）", use_container_width=True):
                remaining = [i for i in range(len(df)) if i not in st.session_state.checked_items]
                random.shuffle(remaining)
                st.session_state.play_order = remaining
                st.session_state.current_index = 0
                st.session_state.show_jp = False
                st.rerun()

        if st.session_state.play_order:
            # 現在のインデックスがチェック済みなら飛ばす
            while st.session_state.current_index < len(st.session_state.play_order):
                curr_idx = st.session_state.play_order[st.session_state.current_index]
                if curr_idx not in st.session_state.checked_items:
                    break
                st.session_state.current_index += 1

            if st.session_state.current_index >= len(st.session_state.play_order):
                st.success("すべての文章が完了しました！")
                if st.button("最初からやり直す"):
                    st.session_state.play_order = []
                    st.session_state.checked_items.clear()
                    st.rerun()
            else:
                idx = st.session_state.play_order[st.session_state.current_index]
                t_en, t_jp = str(df.iloc[idx][col_en]), str(df.iloc[idx][col_jp])

                st.write(f"進捗: **{st.session_state.current_index + 1} / {len(st.session_state.play_order)}**")
                
                st.subheader("🇺🇸 English")
                if hide_text: st.info("（英文非表示）")
                else: st.info(t_en)
                
                b64_en = asyncio.run(get_voice_b64(t_en, v_en, sp_en))
                st.markdown(f'<audio src="data:audio/mp3;base64,{b64_en}" autoplay controls style="width:100%; height:45px;"></audio>', unsafe_allow_html=True)

                if st.button("🔍 和訳を確認"):
                    st.session_state.show_jp = True

                if st.session_state.show_jp:
                    st.success(t_jp)
                    b64_jp = asyncio.run(get_voice_b64(t_jp, "ja-JP-NanamiNeural", 1.0))
                    st.markdown(f'<audio src="data:audio/mp3;base64,{b64_jp}" autoplay controls style="width:100%; height:45px;"></audio>', unsafe_allow_html=True)

                st.divider()
                nav1, nav2, nav3 = st.columns([1, 2, 1])
                
                with nav1:
                    if st.button("⬅️ 前へ", use_container_width=True):
                        new_index = st.session_state.current_index - 1
                        while new_index >= 0:
                            if st.session_state.play_order[new_index] not in st.session_state.checked_items:
                                st.session_state.current_index = new_index
                                break
                            new_index -= 1
                        st.session_state.show_jp = False
                        st.rerun()
                
                with nav2:
                    if st.button("✅ 完了して次へ", use_container_width=True):
                        st.session_state.checked_items.add(idx)
                        st.session_state.current_index += 1
                        st.session_state.show_jp = False
                        st.rerun()

                with nav3:
                    if st.button("➡️ 次へ", use_container_width=True):
                        new_index = st.session_state.current_index + 1
                        while new_index < len(st.session_state.play_order):
                            if st.session_state.play_order[new_index] not in st.session_state.checked_items:
                                st.session_state.current_index = new_index
                                break
                            new_index += 1
                        else:
                            st.session_state.current_index = len(st.session_state.play_order)
                        st.session_state.show_jp = False
                        st.rerun()
else:
    st.info("Excelファイルをアップロードしてください。")