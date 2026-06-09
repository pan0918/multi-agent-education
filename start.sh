#!/bin/bash
# 一键启动前后端

VENV="/Users/frud_/Desktop/DeepTutor/.venv/bin/python3"
PROJECT="/Users/frud_/Desktop/multi-agent-education-main"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

cleanup() {
    echo -e "\n${RED}正在停止所有服务...${NC}"
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    wait $BACKEND_PID $FRONTEND_PID 2>/dev/null
    echo -e "${GREEN}已停止${NC}"
    exit 0
}
trap cleanup SIGINT SIGTERM

# 安装前端依赖（如果还没有）
if [ ! -d "$PROJECT/frontend/node_modules" ]; then
    echo -e "${YELLOW}[0/2] 首次运行，安装前端依赖...${NC}"
    cd "$PROJECT/frontend"
    npm install
    echo ""
fi

# 启动后端
echo -e "${BLUE}[1/2] 启动后端 (port 8000)...${NC}"
cd "$PROJECT/python"
$VENV -m api.main &
BACKEND_PID=$!
sleep 2

# 启动前端（用 npx 确保找到 vite）
echo -e "${BLUE}[2/2] 启动前端 (port 3000)...${NC}"
cd "$PROJECT/frontend"
npx vite --port 3000 &
FRONTEND_PID=$!

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  前后端已启动！${NC}"
echo -e "${GREEN}  后端 API:  http://localhost:8000${NC}"
echo -e "${GREEN}  API 文档:  http://localhost:8000/docs${NC}"
echo -e "${GREEN}  前端界面:  http://localhost:3000${NC}"
echo -e "${GREEN}  按 Ctrl+C 停止所有服务${NC}"
echo -e "${GREEN}========================================${NC}"

wait
