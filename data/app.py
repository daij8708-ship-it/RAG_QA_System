import time
import streamlit as st
import os
import json
from RAG import RagService
from knowledge_base import KnowledgeBaseService
import config_data as config
from file_history_store import FileChatMessageHistory


def _load_messages_from_file(session_id):
    """从文件中加载聊天记录，返回 list[dict]，无文件时返回 None"""
    history = FileChatMessageHistory(session_id, "./chat_history")
    lc_messages = history.messages
    if not lc_messages:
        return None
    return [
        {"role": "user" if msg.type == "human" else "assistant", "content": msg.content}
        for msg in lc_messages
    ]


# 页面配置
st.set_page_config(
    page_title="智能问答助手",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 标题和描述
st.title("智能问答助手")

# ==================== 侧边栏：会话管理 ====================
with st.sidebar:
    st.header("💬 会话")

    # 初始化会话列表
    if "sessions" not in st.session_state:
        st.session_state["sessions"] = {}

        # 从 chat_history 目录恢复已有会话
        chat_dir = "./chat_history"
        if os.path.exists(chat_dir):
            for fname in os.listdir(chat_dir):
                fpath = os.path.join(chat_dir, fname)
                if os.path.isfile(fpath):
                    st.session_state["sessions"][fname] = []

    if "current_session_id" not in st.session_state:
        session_list = list(st.session_state["sessions"].keys())
        if session_list:
            st.session_state["current_session_id"] = session_list[0]
        else:
            st.session_state["current_session_id"] = "默认会话"
            st.session_state["sessions"]["默认会话"] = []

    # 获取所有会话
    session_list = list(st.session_state["sessions"].keys())

    # 会话切换
    cols = st.columns([3, 1])
    with cols[0]:
        selected_session = st.selectbox(
            "选择会话",
            session_list,
            index=session_list.index(st.session_state["current_session_id"]),
            key="session_selector",
            label_visibility="collapsed"
        )
        if selected_session != st.session_state["current_session_id"]:
            st.session_state["current_session_id"] = selected_session
            st.rerun()

    with cols[1]:
        if st.button("🗑️", key="delete_btn", help="删除会话"):
            if len(session_list) > 1:
                # 删除对应的历史文件
                del_path = os.path.join("./chat_history", st.session_state["current_session_id"])
                if os.path.exists(del_path):
                    os.remove(del_path)
                if st.session_state["current_session_id"] in st.session_state["message"]:
                    del st.session_state["message"][st.session_state["current_session_id"]]
                del st.session_state["sessions"][st.session_state["current_session_id"]]
                st.session_state["current_session_id"] = session_list[0]
                st.rerun()

    # 新建会话
    new_session_name = st.text_input(
        "会话名称",
        placeholder="输入会话名...",
        key="new_session_input",
        label_visibility="collapsed"
    )

    if st.button("➕ 新会话", use_container_width=True, key="create_btn"):
        if new_session_name:
            if new_session_name not in st.session_state["sessions"]:
                st.session_state["sessions"][new_session_name] = []
                st.session_state["current_session_id"] = new_session_name
                st.rerun()
        else:
            st.toast("❌ 请输入会话名称")

st.markdown("---")

# 初始化session state
if "message" not in st.session_state:
    st.session_state["message"] = {}

if "rag" not in st.session_state:
    st.session_state["rag"] = RagService()

if "kb_service" not in st.session_state:
    st.session_state["kb_service"] = KnowledgeBaseService()

# 获取当前会话的消息记录
current_session_id = st.session_state["current_session_id"]
if current_session_id not in st.session_state["message"]:
    file_messages = _load_messages_from_file(current_session_id)
    if file_messages:
        st.session_state["message"][current_session_id] = file_messages
    else:
        st.session_state["message"][current_session_id] = [
            {"role": "assistant", "content": "你好👋 有什么可以帮助你的吗？"}
        ]


# 创建两个标签页
tab1, tab2 = st.tabs(["💬 聊天助手", "📤 知识库管理"])


# ==================== 标签页1：聊天助手 ====================
with tab1:
    st.subheader(f"对话: {current_session_id}")

    # 1. 显示对话历史
    for message in st.session_state["message"][current_session_id]:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    # 2. AI回复生成（放在chat_input之前，确保回复显示在输入框上方）
    if st.session_state["message"][current_session_id] and \
       st.session_state["message"][current_session_id][-1]["role"] == "user":

        last_user_message = st.session_state["message"][current_session_id][-1]["content"]

        with st.chat_message("assistant"):
            with st.spinner("思考中..."):
                res_stream = st.session_state["rag"].chain.stream(
                    {"input": last_user_message},
                    {"configurable": {"session_id": current_session_id}}
                )
                ai_res_list = []

                def capture(generator, cache_list):
                    for chunk in generator:
                        cache_list.append(chunk)
                        yield chunk

                st.write_stream(capture(res_stream, ai_res_list))

        # 保存AI回复到历史
        st.session_state["message"][current_session_id].append({
            "role": "assistant",
            "content": "".join(ai_res_list)
        })

        st.rerun()

    # 3. 输入框始终在页面最底部
    prompt = st.chat_input("输入你的问题...")

    if prompt:
        st.session_state["message"][current_session_id].append({"role": "user", "content": prompt})
        st.rerun()




# ==================== 标签页2：知识库管理 ====================
with tab2:
    st.subheader("知识库文件上传")
    st.markdown("上传TXT文件以扩展知识库，系统会自动进行处理和向量化")
    st.markdown("---")

    col1, col2 = st.columns([2, 1])

    with col1:
        # 文件上传器
        uploader_file = st.file_uploader(
            "选择TXT文件上传",
            type=['txt'],
            accept_multiple_files=False,
            help="支持UTF-8编码的纯文本文件"
        )

    with col2:
        st.metric("已处理文件", "自动去重")

    st.markdown("---")

    if uploader_file is not None:
        # 显示文件信息
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("文件名", uploader_file.name)
        with col2:
            st.metric("文件格式", uploader_file.type)
        with col3:
            file_size_kb = uploader_file.size / 1024
            st.metric("文件大小", f"{file_size_kb:.2f} KB")

        st.markdown("---")

        # 处理文件
        try:
            text = uploader_file.getvalue().decode("utf-8")

            with st.spinner("📝 正在载入知识库..."):
                time.sleep(1)  # 给用户反馈的时间
                result = st.session_state["kb_service"].upload_by_str(
                    text,
                    uploader_file.name
                )

            # 显示结果
            if "成功" in result:
                st.success(f"✅ {result}", icon="✅")
                st.balloons()
            else:
                st.info(f"ℹ️ {result}", icon="ℹ️")

        except Exception as e:
            st.error(f"❌ 处理失败: {str(e)}", icon="❌")

    # 已上传文件列表
    st.markdown("---")
    with st.expander("📂 已上传文件", expanded=True):
        sources = st.session_state["kb_service"].list_sources()
        if sources:
            for i, src in enumerate(sources):
                cols = st.columns([5, 1])
                with cols[0]:
                    st.write(f"📄 {src}")
                with cols[1]:
                    if st.button("🗑️ 删除", key=f"del_source_{i}"):
                        st.session_state["kb_service"].delete_by_source(src)
                        st.toast(f"已删除: {src}")
                        st.rerun()
        else:
            st.info("暂无已上传的文件")

    # 使用说明
    with st.expander("📖 使用说明"):
        st.markdown("""
        ### 上传指南
        1. **准备文件**: 确保是UTF-8编码的TXT文件
        2. **上传文件**: 点击"选择TXT文件上传"并选择文件
        3. **自动处理**: 系统自动进行分块和向量化
        4. **去重机制**: 相同内容不会重复处理

        ### 最佳实践
        - 📄 建议文件大小: 10KB - 10MB
        - 📚 可上传内容: 产品文档、规章制度、知识库、FAQ等
        - 🔄 定期更新: 根据需要更新知识库内容
        - ⏱️ 处理时间: 通常在几秒内完成
        """)


# # 页脚
# st.markdown("---")
# col1, col2, col3 = st.columns(3)
# with col1:
#     st.caption("🚀 RAG智能问答系统 v1.0")
# with col2:
#     st.caption("⚡ 由LangChain + Streamlit驱动")
# with col3:
#     st.caption("💾 数据安全存储本地")
