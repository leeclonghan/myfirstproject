
import streamlit as st
import pandas as pd
from datetime import date
import requests
from supabase import create_client

# ==========================================
# 1. 페이지 기본 설정
# ==========================================

st.set_page_config(
    page_title="우리반 수행평가 & 시험 캘린더",
    page_icon="📅",
    layout="wide"
)

st.title("📅 우리반 수행평가 & 시험 디데이 캘린더")
st.markdown(
    "동아리 프로젝트로 제작된 수행평가 일정 관리 서비스입니다. "
    "(Supabase 데이터베이스 및 디스코드 실시간 알림 연동)"
)
st.write("---")


# ==========================================
# 2. 보안 정보 불러오기
# ==========================================

try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
    DISCORD_WEBHOOK_URL = st.secrets.get(
        "DISCORD_WEBHOOK_URL", ""
    )
except Exception as e:
    st.error(f"연결 정보 설정 오류: {e}")
    st.stop()


# ==========================================
# 3. Supabase 연결
# ==========================================

@st.cache_resource
def get_supabase_client(url, key):
    return create_client(url, key)


try:
    supabase = get_supabase_client(
        SUPABASE_URL,
        SUPABASE_KEY
    )
except Exception as e:
    st.error(f"Supabase 연결 실패: {e}")
    st.stop()


# ==========================================
# 4. Supabase에서 일정 불러오기
# ==========================================

def load_data_from_supabase():
    try:
        response = (
            supabase.table("events")
            .select("*")
            .order("due_date")
            .execute()
        )

        data = response.data or []

        if not data:
            return pd.DataFrame(
                columns=["과목", "구분", "내용", "마감일"]
            )

        df = pd.DataFrame(data)

        df = df.rename(columns={
            "subject": "과목",
            "category": "구분",
            "content": "내용",
            "due_date": "마감일"
        })

        df["마감일"] = pd.to_datetime(
            df["마감일"]
        ).dt.date

        return df

    except Exception as e:
        st.error(f"일정을 불러오는 중 오류가 발생했습니다: {e}")
        return pd.DataFrame(
            columns=["과목", "구분", "내용", "마감일"]
        )


# ==========================================
# 5. Discord 알림
# ==========================================

CALENDAR_SITE_URL = (
    "https://myfirstproject-gsj9lvhdmkvcitrn59n3j9.streamlit.app/"
)


def send_discord_alert(subject, category, content, due_date):

    if not DISCORD_WEBHOOK_URL:
        return False

    try:
        delta = (due_date - date.today()).days

        if delta > 0:
            dday_str = f"⏳ D-{delta}"
        elif delta == 0:
            dday_str = "🔥 D-Day"
        else:
            dday_str = f"✅ 완료 (D+{abs(delta)})"

        message = {
            "content": (
                "🚨 **[신규 일정 등록] 우리 반의 새로운 일정이 추가되었습니다!** 🚨\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📌 **과목명:** {subject}\n"
                f"🏷️ **구 분:** {category}\n"
                f"📝 **내 용:** {content}\n"
                f"📅 **일 정:** {due_date.strftime('%Y년 %m월 %d일')} ({dday_str})\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🔗 **[캘린더 웹사이트 바로가기]({CALENDAR_SITE_URL})**"
            )
        }

        response = requests.post(
            DISCORD_WEBHOOK_URL,
            json=message,
            timeout=10
        )

        return response.status_code in (200, 204)

    except requests.RequestException:
        return False


# ==========================================
# 6. 일정 등록
# ==========================================

st.sidebar.header("➕ 새로운 일정 추가")

with st.sidebar.form(key="event_form", clear_on_submit=True):

    subject = st.text_input(
        "과목명",
        placeholder="예: 국어, 화학I"
    )

    category = st.selectbox(
        "구분",
        ["수행평가", "지필평가", "동아리/기타"]
    )

    content = st.text_area(
        "상세 내용",
        placeholder="수행평가 주제 및 준비물 등"
    )

    due_date = st.date_input(
        "마감일 / 시험일",
        value=date.today()
    )

    submit_button = st.form_submit_button(
        label="일정 등록하기",
        use_container_width=True
    )


# ==========================================
# 7. 등록 결과 처리
# ==========================================

if submit_button:

    st.sidebar.info("진단: 등록 버튼 클릭이 감지되었습니다.")

    if not subject.strip() or not content.strip():

        st.sidebar.error(
            "❌ 과목명과 상세 내용을 입력해주세요."
        )

    elif len(subject.strip()) > 80 or len(content.strip()) > 2000:

        st.sidebar.error(
            "❌ 과목명은 80자, 상세 내용은 2000자 이내로 입력해주세요."
        )

    else:

        event_data = {
            "subject": subject.strip(),
            "category": category,
            "content": content.strip(),
            "due_date": due_date.isoformat()
        }

        try:

            with st.spinner("Supabase에 일정을 저장하는 중..."):

                result = (
                    supabase.table("events")
                    .insert(event_data)
                    .execute()
                )

            if not result.data:
                raise RuntimeError(
                    "Supabase에서 저장 결과를 반환하지 않았습니다."
                )

            st.sidebar.success(
                "✅ Supabase 저장 성공!"
            )

            st.sidebar.write(
                f"저장된 일정 ID: {result.data[0].get('id', '확인 불가')}"
            )

            with st.spinner("Discord 알림을 전송하는 중..."):

                alert_success = send_discord_alert(
                    subject.strip(),
                    category,
                    content.strip(),
                    due_date
                )

            if alert_success:

                st.sidebar.success(
                    f"🎉 {subject} 일정 저장 및 Discord 알림 전송 완료!"
                )

            else:

                st.sidebar.warning(
                    f"✅ {subject} 일정은 저장되었습니다. "
                    "Discord 알림은 전송되지 않았습니다."
                )

            st.rerun()

        except Exception as e:

            st.sidebar.error(
                f"❌ 일정 저장 실패: {type(e).__name__}: {e}"
            )


# ==========================================
# 8. 저장된 일정 불러오기
# ==========================================

df_all = load_data_from_supabase()


# ==========================================
# 9. 메인 화면: D-Day 대시보드
# ==========================================

if not df_all.empty:

    today = date.today()

    def calculate_dday(target_date):

        delta = (target_date - today).days

        if delta == 0:
            return "🔥 D-Day"

        elif delta > 0:
            return f"⏳ D-{delta}"

        else:
            return f"✅ 완료 (D+{abs(delta)})"

    df_all["디데이"] = df_all["마감일"].apply(
        calculate_dday
    )

    df_all = df_all.sort_values(
        by="마감일"
    )

    # 가장 가까운 일정
    st.subheader("🚨 가장 가까운 주요 일정")

    upcoming_df = df_all[
        df_all["마감일"] >= today
    ].head(3)

    if not upcoming_df.empty:

        cols = st.columns(len(upcoming_df))

        for idx, (_, row) in enumerate(
            upcoming_df.iterrows()
        ):

            with cols[idx]:

                st.info(
                    f"**[{row['구분']}] {row['과목']}**\n\n"
                    f"### {row['디데이']}\n\n"
                    f"📅 {row['마감일']}"
                )

    else:

        st.success(
            "🎉 다가오는 남은 일정이 없습니다! 여유를 즐기세요."
        )

    st.write("")

    # 전체 일정
    st.subheader("📋 전체 일정 리스트")

    filter_category = st.multiselect(
        "보기 설정 (구분 필터)",
        options=[
            "수행평가",
            "지필평가",
            "동아리/기타"
        ],
        default=[
            "수행평가",
            "지필평가",
            "동아리/기타"
        ]
    )

    filtered_df = df_all[
        df_all["구분"].isin(filter_category)
    ]

    display_df = filtered_df[
        ["디데이", "과목", "구분", "내용", "마감일"]
    ].reset_index(drop=True)

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info(
        "아직 등록된 일정이 없습니다. "
        "왼쪽 사이드바에서 새로운 일정을 등록해보세요!"
    )
