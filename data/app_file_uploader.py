# 基于Streamlit完成WEB网页上传服务
# pip install streamlit
#Streamlit:当WEB页面元素发生变化，则代码重新执行一遍  解决办法：session_state
import time

import streamlit as st
from knowledge_base import KnowledgeBaseService

#添加网页标题
st.title("知识库更新服务")


#file_uploader
uploader_file = st.file_uploader(
    "请上传TXT文件",
    type=['txt'],
    accept_multiple_files=False,  #False表示不接受多个文件同时上传
)

#session_state就是一个字典
if "service" not in st.session_state:
    st.session_state["service"] = KnowledgeBaseService()

if uploader_file is not None:   #如果文件已经上传
    file_name = uploader_file.name   #提取文件信息
    file_type = uploader_file.type
    file_size = uploader_file.size / 1024   #KB

    st.subheader(f"文件名：{file_name}")
    st.write(f"格式：{file_type} | 大小：{file_size:.2f} KB")

    #get_value -> bytes -> decode('utf-8')
    text = uploader_file.getvalue().decode("utf-8")

    with st.spinner("载入知识库中...."):
        time.sleep(3)
        result = st.session_state["service"].upload_by_str(text,file_name)
        st.write(result)



