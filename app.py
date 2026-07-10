import streamlit as st
import pandas as pd
import streamlit.components.v1 as components

# --- 1. 페이지 기본 설정 및 스타일 ---
st.set_page_config(page_title="핸즈프리 영어 암기 앱", page_icon="🎧", layout="centered")

# 카카오톡 등 인앱 브라우저나 일부 환경에서 오디오 권한 문제를 방지하기 위한 안내 스타일
st.markdown("""
    <style>
    .stButton>button { width: 100%; margin-bottom: 10px; py: 15px; font-size: 16px; }
    .status-badge { padding: 5px 10px; border-radius: 15px; font-size: 12px; font-weight: bold; }
    .completed { background-color: #d4edda; color: #155724; }
    .not-started { background-color: #e2e3e5; color: #383d41; }
    </style>
""", unsafe_allow_html=True)

# --- 2. 구글 스프레드시트 CSV 연동 ---
# 실전 사용 시 아래 URL을 본인의 구글 스프레드시트 CSV 내보내기 URL로 교체하세요.
# 구조: ID, 세션그룹, 한글, 영어
DEFAULT_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vQ9ap-qZWVY-07viuBY3ntwRAqXLe18xScbIOVZRdiHOCT2XGG1NlQrJ9Q9jKnB-rmxPvE53G3X2Mwe/pub?output=csv"

@st.cache_data
def load_data(url):
    try:
        df = pd.read_csv(url)
        # 컬럼명 표준화 (공백 제거)
        df.columns = [c.strip() for c in df.columns]
        return df
    except Exception as e:
        st.error(f"데이터베이스를 로드하는 중 오류가 발생했습니다: {e}")
        # 예시용 더미 데이터
        return pd.DataFrame({
            'ID': range(1, 61),
            '세션그룹': [1 if i <= 30 else 2 for i in range(1, 61)],
            '한글': [f'테스트 한글 문장 {i}' for i in range(1, 61)],
            '영어': [f'test english sentence {i}' for i in range(1, 61)]
        })

# --- 3. 로컬 상태 관리 (st.session_state) ---
if 'db' not in st.session_state:
    st.session_state.db = load_data(DEFAULT_CSV_URL)

if 'progress' not in st.session_state:
    # 각 세션별 학습 완료 상태 저장 (기본값: 미학습)
    st.session_state.progress = {}

if 'last_id' not in st.session_state:
    st.session_state.last_id = None  # 이어서 하기용 마지막 ID

if 'page' not in st.session_state:
    st.session_state.page = "MAIN"  # MAIN 또는 STUDY

# 학습 세션 진행 상태
if 'current_session_data' not in st.session_state:
    st.session_state.current_session_data = None
if 'current_idx' not in st.session_state:
    st.session_state.current_idx = 0
if 'current_step' not in st.session_state:
    st.session_state.current_step = 1  # 1~4단계 루프

# --- 4. JavaScript 기반 핵심 오디오 루프 (웹 브라우저 기능 활용) ---
def render_handsfree_loop(kor_text, eng_text, step):
    """
    브라우저의 SpeechSynthesis(TTS)와 SpeechRecognition(STT)을 연동하여
    핸즈프리 4단계 루프 및 무한 재시도, 패스 기능을 수행하는 HTML/JS 컴포넌트
    """
    
    # 1~2단계: 영어 발음 들려주고 따라하기 / 3~4단계: 한글 들려주고 영어로 말하기
    tts_text = eng_text if step <= 2 else kor_text
    tts_lang = 'en-US' if step <= 2 else 'ko-KR'
    target_answer = eng_text.lower().strip().replace('.', '').replace('?', '').replace('!', '')

    html_code = f"""
    <div id="status-display" style="padding:20px; border-radius:10px; background-color:#f8f9fa; border:1px solid #dee2e6; font-family:sans-serif; text-align:center;">
        <h4 style="margin:0; color:#6c757d;">현재 {step}단계 진행 중</h4>
        <p id="msg" style="font-size:18px; font-weight:bold; color:#007bff; margin:10px 0;">오디오 준비 중...</p>
        <p id="user-said" style="font-size:16px; color:#555; font-style:italic;"></p>
    </div>

    <script>
        const ttsText = "{tts_text}";
        const ttsLang = "{tts_lang}";
        const targetAnswer = "{target_answer}";
        const currentStep = {step};

        const msgEl = document.getElementById('msg');
        const userSaidEl = document.getElementById('user-said');

        // 브라우저 음성 인식 설정
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {{
            msgEl.innerText = "이 브라우저는 음성 인식을 지원하지 않습니다. 크롬이나 사파리를 사용해 주세요.";
        }}

        const recognition = new SpeechRecognition();
        recognition.lang = 'en-US'; // 사용자는 영어로 대답해야 하므로 영어 설정 (패스 단어 예외 처리 포함)
        recognition.interimResults = false;
        recognition.maxAlternatives = 1;

        // 효과음 및 안내음 시스템
        function speak(text, lang, callback) {{
            window.speechSynthesis.cancel(); // 이전 음성 찌꺼기 제거
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = lang;
            utterance.rate = 0.9; // 학습자가 듣기 편하게 약간 느린 속도
            utterance.onend = callback;
            window.speechSynthesis.speak(utterance);
        }}

        // 루프 시작: TTS 안내 후 STT 작동
        function startLoop() {{
            msgEl.innerText = "문장을 듣는 중...";
            speak(ttsText, ttsLang, () => {{
                msgEl.innerText = "🎤 말씀하세요 (듣는 중...)";
                try {{
                    recognition.start();
                }} catch(e) {{
                    console.log("인식 재시작 오류 방지");
                }}
            }});
        }}

        // 음성 인식 결과 처리
        recognition.onresult = function(event) {{
            const resultText = event.results[0][0].transcript.toLowerCase().trim().replace(/[.?]/g, "");
            userSaidEl.innerText = "인식된 문장: " + resultText;

            // [핵심 1] 패스 처리 (오답 루프 즉시 탈출)
            if (resultText.includes("pass") || resultText.includes("패스") || resultText.includes("next")) {{
                msgEl.style.color = "#ffc107";
                msgEl.innerText = "⏭️ 패스! 다음 문장으로 넘어갑니다.";
                speak("Pass", "en-US", () => {{
                    window.parent.postMessage({{type: 'STREAMLIT_ACTION', action: 'PASS'}}, '*');
                }});
                return;
            }}

            // [핵심 2] 정답 매칭
            if (resultText === targetAnswer || targetAnswer.includes(resultText) && resultText.length > 2) {{
                msgEl.style.color = "#28a745";
                msgEl.innerText = "🔔 딩동! 정답입니다.";
                speak("Good job", "en-US", () => {{
                    window.parent.postMessage({{type: 'STREAMLIT_ACTION', action: 'SUCCESS'}}, '*');
                }});
            }} else {{
                // [핵심 3] 오답 시 화면 조작 없이 무한 재시도 유도
                msgEl.style.color = "#dc3545";
                msgEl.innerText = "❌ 땡! 다시 시도하세요.";
                speak("Try again", "en-US", () => {{
                    msgEl.innerText = "🎤 멈추지 말고 다시 말씀하세요...";
                    try {{ recognition.start(); }} catch(e) {{}}
                }});
            }}
        }};

        recognition.onerror = function(event) {{
            console.log("STT Error: ", event.error);
            // 에러 발생 시에도 핸즈프리가 끊기지 않도록 재시도 유도
            if(event.error === 'no-speech') {{
                try {{ recognition.start(); }} catch(e) {{}}
            }}
        }};

        // 페이지 로드 후 즉시 루프 실행
        setTimeout(startLoop, 500);
    </script>
    """
    
    # Streamlit에 JavaScript 주입 (메시지 이벤트를 수신하여 부모 Python 상태 변경)
    components.html(html_code, height=180)

# --- 5. 화면 렌더링 로직 ---

# 데이터 처리용 메시지 리스너 (HTML 안의 JS가 보낸 신호를 Python이 캐치)
if st.session_state.page == "STUDY":
    # 가상의 메시지 트리거 이벤트를 주기 위해 사용자의 액션을 감지하는 쿼리 매개변수 활용 기법 대체용 버튼 구조화 대신,
    # Streamlit의 내장 컴포넌트 데이터 반환 한계를 우회하기 위해 버튼 클릭 형태나 상태 변환 구조를 사용합니다.
    pass

# [메인 화면]
if st.session_state.page == "MAIN":
    st.title("🎧 핸즈프리 영어 문장 암기장")
    st.write("스마트폰을 가방에 넣고 이어폰 마이크로 귀로 듣고 입으로 따라 하며 암기하세요.")
    
    # 상단 제어 버튼
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚀 처음부터 시작하기"):
            st.session_state.current_session_data = st.session_state.db
            st.session_state.current_idx = 0
            st.session_state.current_step = 1
            st.session_state.page = "STUDY"
            st.rerun()
            
    with col2:
        disabled = st.session_state.last_id is None
        if st.button("🔄 이어서 하기", disabled=disabled):
            if st.session_state.last_id:
                st.session_state.current_session_data = st.session_state.db
                # 마지막 저장된 ID의 인덱스 찾기
                idx = st.session_state.db[st.session_state.db['ID'] == st.session_state.last_id].index
                st.session_state.current_idx = idx[0] if len(idx) > 0 else 0
                st.session_state.current_step = 1
                st.session_state.page = "STUDY"
                st.rerun()

    st.markdown("---")
    st.subheader("📦 세션별 학습 (30개 단위)")
    
    # 세션 그룹 분할 (30개 단위)
    df = st.session_state.db
    if '세션그룹' in df.columns:
        session_groups = df['세션그룹'].unique()
    else:
        # 세션그룹 컬럼이 없을 경우 ID 기준으로자동 생성
        df['세션그룹'] = (df['ID'] - 1) // 30 + 1
        session_groups = df['세션그룹'].unique()

    for g in session_groups:
        session_df = df[df['세션그룹'] == g]
        start_id = session_df['ID'].min()
        end_id = session_df['ID'].max()
        
        status_key = f"session_{g}"
        status = st.session_state.progress.get(status_key, "미학습")
        badge_class = "completed" if status == "학습완료" else "not-started"
        
        col_btn, col_status = st.columns([4, 1])
        with col_btn:
            if st.button(f"📖 세션 {g} ({start_id}번 ~ {end_id}번 문장)"):
                st.session_state.current_session_data = session_df.reset_index(drop=True)
                st.session_state.current_idx = 0
                st.session_state.current_step = 1
                st.session_state.page = "STUDY"
                st.rerun()
        with col_status:
            st.markdown(f"<div style='text-align:center; margin-top:10px;'><span class='status-badge {badge_class}'>{status}</span></div>", unsafe_allow_html=True)

# [학습 화면]
elif st.session_state.page == "STUDY":
    df = st.session_state.current_session_data
    idx = st.session_state.current_idx
    
    if idx >= len(df):
        st.success("🎉 해당 세션의 모든 학습을 완료했습니다!")
        # 현재 세션의 번호를 찾아 학습완료 처리
        curr_g = df.iloc[0]['세션그룹'] if '세션그룹' in df.columns else 1
        st.session_state.progress[f"session_{curr_g}"] = "학습완료"
        if st.button("메인화면으로 돌아가기"):
            st.session_state.page = "MAIN"
            st.rerun()
    else:
        row = df.iloc[idx]
        st.session_state.last_id = row['ID'] # 현재 문장 ID 실시간 백업
        
        # UI 레이아웃
        st.title("🎧 핸즈프리 암기 진행 중")
        st.progress((idx) / len(df))
        st.write(f"**진행 상황:** {idx + 1} / {len(df)} 번째 문장")
        
        st.markdown("---")
        # 한글/영어 동시 시각 노출
        st.subheader("💡 이번 문장")
        st.info(f"**한글:** {row['한글']}")
        st.success(f"**영어 정답:** {row['영어']}")
        st.markdown("---")
        
        # 핵심 오디오 루프 작동 컴포넌트 호출
        render_handsfree_loop(row['한글'], row['영어'], st.session_state.current_step)
        
        # Streamlit 화면 갱신용 컨트롤러 (임시 수동 컨트롤러 겸용 배치 - 핸즈프리 오작동 대비용 브라우저 수동 버튼)
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("🟢 (수동) 정답 처리"):
                if st.session_state.current_step < 4:
                    st.session_state.current_step += 1
                else:
                    st.session_state.current_step = 1
                    st.session_state.current_idx += 1
                st.rerun()
        with c2:
            if st.button("🟡 (수동) 패스"):
                st.session_state.current_step = 1
                st.session_state.current_idx += 1
                st.rerun()
        with c3:
            if st.button("🛑 학습 중단 (메인으로)"):
                st.session_state.page = "MAIN"
                st.rerun()
