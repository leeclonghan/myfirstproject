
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
# 4. 일정 불러오기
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
                columns=[
                    "id", "과목", "구분", "내용", "마감일"
                ]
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
        st.error(f"일정 불러오기 실패: {e}")
        st.stop()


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

with st.sidebar.form(
    key="event_form",
    clear_on_submit=True
):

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
        "일정 등록하기",
        use_container_width=True
    )


# ==========================================
# 7. 결과 메시지
# ==========================================

if "flash_message" in st.session_state:

    message_type, message_text = (
        st.session_state.pop("flash_message")
    )

    if message_type == "success":
        st.sidebar.success(message_text)

    elif message_type == "warning":
        st.sidebar.warning(message_text)

    else:
        st.sidebar.error(message_text)


# ==========================================
# 8. 신규 일정 저장
# ==========================================

if submit_button:

    if not subject.strip() or not content.strip():

        st.sidebar.error(
            "과목명과 상세 내용을 입력해주세요."
        )

    elif (
        len(subject.strip()) > 80
        or len(content.strip()) > 2000
    ):

        st.sidebar.error(
            "과목명은 80자, 상세 내용은 2000자 이내로 입력해주세요."
        )

    else:

        event_data = {
            "subject": subject.strip(),
            "category": category,
            "content": content.strip(),
            "due_date": due_date.isoformat()
        }

        try:

            result = (
                supabase.table("events")
                .insert(event_data)
                .select("*")
                .execute()
            )

            if not result.data:
                raise RuntimeError("저장 결과를 확인할 수 없습니다.")

            alert_success = send_discord_alert(
                subject.strip(),
                category,
                content.strip(),
                due_date
            )

            if alert_success:
                st.session_state.flash_message = (
                    "success",
                    f"🎉 {subject} 일정 저장 및 Discord 알림 전송 완료!"
                )
            else:
                st.session_state.flash_message = (
                    "warning",
                    f"✅ {subject} 일정 저장 완료! Discord 알림은 전송되지 않았습니다."
                )

            st.rerun()

        except Exception as e:

            st.sidebar.error(
                f"일정 저장 실패: {type(e).__name__}: {e}"
            )


# ==========================================
# 9. 저장된 일정 불러오기
# ==========================================

df_all = load_data_from_supabase()


# ==========================================
# 10. D-Day 계산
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


# ==========================================
# 11. 가장 가까운 주요 일정
# ==========================================

st.subheader("🚨 가장 가까운 주요 일정")

if not df_all.empty:

    upcoming_df = df_all[
        df_all["마감일"] >= date.today()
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
            "🎉 다가오는 남은 일정이 없습니다!"
        )

else:

    st.info(
        "아직 등록된 일정이 없습니다. "
        "왼쪽 사이드바에서 새로운 일정을 등록해보세요!"
    )


# ==========================================
# 12. 전체 일정 리스트
# ==========================================

st.write("")
st.subheader("📋 전체 일정 리스트")

if not df_all.empty:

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

    st.caption(
        f"전체 등록 일정: {len(df_all)}개"
    )

else:

    st.caption("등록된 일정이 없습니다.")


# ==========================================
# 13. 일정 수정 및 삭제
# ==========================================

st.write("---")
st.subheader("🛠️ 일정 수정 및 삭제")

st.caption(
    "등록된 일정을 선택하여 내용을 수정하거나 삭제할 수 있습니다. "
    "변경 사항은 모든 사용자에게 적용됩니다."
)

if not df_all.empty:

    # 일정 선택용 ID
    event_ids = df_all["id"].astype(str).tolist()

    # 일정 선택창에 표시할 이름
    event_labels = {}

    for _, row in df_all.iterrows():

        event_id = str(row["id"])

        event_labels[event_id] = (
            f"[{row['구분']}] {row['과목']} - "
            f"{row['내용'][:30]} ({row['마감일']})"
        )

    selected_id = st.selectbox(
        "수정하거나 삭제할 일정 선택",
        options=event_ids,
        format_func=lambda x: event_labels.get(x, x),
        key="manage_event_id"
    )

    selected_row = df_all[
        df_all["id"].astype(str) == selected_id
    ].iloc[0]

    # --------------------------------------
    # 일정 수정
    # --------------------------------------

    st.markdown("### ✏️ 일정 수정")

    with st.form(
        key="edit_event_form"
    ):

        edit_subject = st.text_input(
            "과목명",
            value=str(selected_row["과목"])
        )

        categories = [
            "수행평가",
            "지필평가",
            "동아리/기타"
        ]

        current_category = str(selected_row["구분"])

        edit_category = st.selectbox(
            "구분",
            categories,
            index=categories.index(current_category)
            if current_category in categories else 0
        )

        edit_content = st.text_area(
            "상세 내용",
            value=str(selected_row["내용"])
        )

        edit_due_date = st.date_input(
            "마감일 / 시험일",
            value=selected_row["마감일"]
        )

        update_button = st.form_submit_button(
            "수정 내용 저장하기",
            use_container_width=True
        )

    if update_button:

        if not edit_subject.strip() or not edit_content.strip():

            st.error(
                "과목명과 상세 내용을 입력해주세요."
            )

        elif (
            len(edit_subject.strip()) > 80
            or len(edit_content.strip()) > 2000
        ):

            st.error(
                "과목명은 80자, 상세 내용은 2000자 이내로 입력해주세요."
            )

        else:

            updated_data = {
                "subject": edit_subject.strip(),
                "category": edit_category,
                "content": edit_content.strip(),
                "due_date": edit_due_date.isoformat()
            }

            try:

                result = (
                    supabase.table("events")
                    .update(updated_data)
                    .eq("id", selected_id)
                    .select("id")
                    .execute()
                )

                if not result.data:
                    raise RuntimeError(
                        "수정된 일정이 없습니다. 권한이나 일정 ID를 확인해주세요."
                    )

                st.session_state.flash_message = (
                    "success",
                    "일정이 성공적으로 수정되었습니다!"
                )

                st.rerun()

            except Exception as e:

                st.error(
                    f"일정 수정 실패: {type(e).__name__}: {e}"
                )

    st.write("")

    # --------------------------------------
    # 일정 삭제
    # --------------------------------------

    st.markdown("### 🗑️ 일정 삭제")

    st.warning(
        "삭제한 일정은 데이터베이스에서 영구적으로 삭제됩니다. "
        "삭제 후에는 복구할 수 없습니다."
    )

    delete_confirm = st.checkbox(
        "선택한 일정을 정말 삭제하겠습니다.",
        key="delete_confirm"
    )

    if st.button(
        "선택한 일정 삭제하기",
        type="primary",
        use_container_width=True
    ):

        if not delete_confirm:

            st.error(
                "삭제 확인란에 먼저 체크해주세요."
            )

        else:

            try:

                result = (
                    supabase.table("events")
                    .delete()
                    .eq("id", selected_id)
                    .select("id")
                    .execute()
                )

                if not result.data:
                    raise RuntimeError(
                        "삭제된 일정이 없습니다. 권한이나 일정 ID를 확인해주세요."
                    )

                st.session_state.flash_message = (
                    "success",
                    "선택한 일정이 영구적으로 삭제되었습니다."
                )

                st.rerun()

            except Exception as e:

                st.error(
                    f"일정 삭제 실패: {type(e).__name__}: {e}"
                )

else:

    st.info(
        "수정하거나 삭제할 일정이 없습니다. "
        "먼저 새로운 일정을 등록해주세요."
    )


# ==========================================
# 14. 데이터 새로고침
# ==========================================

st.write("")

if st.button(
    "🔄 일정 새로고침",
    use_container_width=True
):
    st.rerun()
