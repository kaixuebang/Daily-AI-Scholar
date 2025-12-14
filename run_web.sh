#!/bin/bash
# 启动 Web 管理界面

cd "$(dirname "$0")"
streamlit run src/app.py

