#!/bin/bash 

# Claude & SCL 路径修复工具 
# 完整版本 - 解决所有路径配置问题 

echo "=== Claude & SCL 路径修复工具 ===" 
echo "开始检测和修复路径配置问题..." 

# 颜色定义 
RED='\033[0;31m' 
GREEN='\033[0;32m' 
YELLOW='\033[1;33m' 
BLUE='\033[0;34m' 
NC='\033[0m' 

# 检查npm是否安装
if ! command -v npm &> /dev/null; then
    echo -e "${RED}✗ npm未安装，请先安装Node.js和npm${NC}"
    exit 1
fi

# 步骤1: 检测系统环境 
echo -e "${BLUE}[1/7] 检测系统环境...${NC}"
if [ -f /etc/os-release ]; then
    source /etc/os-release
    echo "系统: $PRETTY_NAME"
else
    echo "系统: $(uname -a | cut -d ' ' -f1,3)"
fi
echo "用户: $(whoami)" 
echo "" 

# 步骤2: 检测npm全局安装路径 
echo -e "${BLUE}[2/7] 检测npm全局安装路径...${NC}"
# 改进的npm全局路径检测
NPM_GLOBAL_PATH=$(npm root -g 2>/dev/null)
if [ -z "$NPM_GLOBAL_PATH" ]; then
    echo -e "${YELLOW}⚠️  无法获取npm全局路径，尝试使用默认路径${NC}"
    # 尝试常见的npm全局路径
    if [ -d "/usr/lib/node_modules" ]; then
        NPM_GLOBAL_PATH="/usr/lib/node_modules"
    elif [ -d "$HOME/.npm-global/lib/node_modules" ]; then
        NPM_GLOBAL_PATH="$HOME/.npm-global/lib/node_modules"
    elif [ -d "$HOME/.node_modules" ]; then
        NPM_GLOBAL_PATH="$HOME/.node_modules"
    else
        echo -e "${RED}✗ 未找到有效的npm全局路径${NC}"
        exit 1
    fi
fi

echo "npm全局路径: $NPM_GLOBAL_PATH"
# 检测npm bin目录
NPM_BIN_PATH=""
if command -v npm &> /dev/null; then
    # 尝试不同的方式获取bin路径
    # 1. 直接使用npm bin命令
    BIN_PATH=$(npm bin -g 2>/dev/null)
    if [ -n "$BIN_PATH" ]; then
        NPM_BIN_PATH="$BIN_PATH"
    # 2. 从node_modules路径推导
    elif [[ "$NPM_GLOBAL_PATH" == *"node_modules" ]]; then
        NPM_BIN_PATH="${NPM_GLOBAL_PATH%node_modules}bin"
    # 3. 使用常见的bin路径
    elif [ -d "/usr/local/bin" ]; then
        NPM_BIN_PATH="/usr/local/bin"
    elif [ -d "$HOME/.npm-global/bin" ]; then
        NPM_BIN_PATH="$HOME/.npm-global/bin"
    else
        NPM_BIN_PATH="$NPM_GLOBAL_PATH/../bin"
    fi
fi
echo "npm bin路径: $NPM_BIN_PATH"
echo "" 

# 步骤3: 检测包安装状态 
echo -e "${BLUE}[3/7] 检测包安装状态...${NC}" 

# 检测Claude Code 
if [ -d "$NPM_GLOBAL_PATH/@anthropic-ai" ]; then 
    echo -e "${GREEN}✓ Claude Code已安装${NC}" 
else 
    echo -e "${RED}✗ Claude Code未找到${NC}"
    echo -e "${YELLOW}建议: npm install -g @anthropic-ai/claude-cli${NC}"
fi 

# 检测Switch Claude CLI 
if [ -d "$NPM_GLOBAL_PATH/switch-claude-cli" ]; then 
    echo -e "${GREEN}✓ Switch Claude CLI已安装${NC}" 
else 
    echo -e "${RED}✗ Switch Claude CLI未找到${NC}"
    echo -e "${YELLOW}建议: npm install -g switch-claude-cli${NC}"
fi 

echo "" 

# 步骤4: 修复环境变量配置 
echo -e "${BLUE}[4/7] 修复环境变量配置...${NC}" 

# 备份现有的.bashrc 
if [ -f ~/.bashrc ]; then 
    cp ~/.bashrc ~/.bashrc.backup.$(date +%Y%m%d_%H%M%S)
    echo -e "${GREEN}✓ 已备份.bashrc${NC}" 
fi 

# 创建新的环境变量配置 - 先检查是否已存在类似配置
if ! grep -q "# === Claude & SCL 路径修复配置 ===" ~/.bashrc; then
    # 使用echo而不是here-document来避免语法问题
    echo "" >> ~/.bashrc
    echo "# === Claude & SCL 路径修复配置 ===" >> ~/.bashrc
    echo "# 添加npm全局包路径到系统PATH" >> ~/.bashrc
    echo "export PATH=\"$HOME/.npm-global/bin:$PATH\"" >> ~/.bashrc
    echo "" >> ~/.bashrc
    echo "# Node.js模块路径配置" >> ~/.bashrc
    echo "if command -v npm &> /dev/null; then" >> ~/.bashrc
    echo "    export NODE_PATH=\"\$(npm root -g)\"" >> ~/.bashrc
    echo "fi" >> ~/.bashrc
    
    echo -e "${GREEN}✓ 环境变量配置已添加${NC}"
else
    echo -e "${YELLOW}⚠️  配置已存在，跳过添加${NC}"
fi

echo -e "${GREEN}✓ 环境变量配置完成${NC}" 
echo "" 

# 步骤5: 创建符号链接 
echo -e "${BLUE}[5/7] 创建系统符号链接...${NC}" 

# 定义可能的bin路径列表用于搜索可执行文件
POSSIBLE_BIN_PATHS=("$NPM_BIN_PATH" "/usr/local/bin" "/usr/bin" "$HOME/.npm-global/bin")

# 函数：查找可执行文件的真实路径
find_executable() {
    local cmd_name=$1
    local found_path=""
    
    # 首先尝试直接在PATH中查找
    if command -v "$cmd_name" &> /dev/null; then
        found_path=$(command -v "$cmd_name")
        echo "$found_path"
        return 0
    fi
    
    # 然后在可能的bin路径中查找
    for bin_path in "${POSSIBLE_BIN_PATHS[@]}"; do
        if [ -n "$bin_path" ] && [ -f "$bin_path/$cmd_name" ]; then
            found_path="$bin_path/$cmd_name"
            echo "$found_path"
            return 0
        fi
    done
    
    # 最后尝试在全局node_modules路径中查找
    if [ -f "$NPM_GLOBAL_PATH/.bin/$cmd_name" ]; then
        found_path="$NPM_GLOBAL_PATH/.bin/$cmd_name"
        echo "$found_path"
        return 0
    fi
    
    # 未找到
    echo ""
    return 1
}

# 创建符号链接的函数
create_symlink() {
    local cmd_name=$1
    local target_path=$(find_executable "$cmd_name")
    local symlink_path="/usr/local/bin/$cmd_name"
    
    if [ -n "$target_path" ]; then
        sudo ln -sf "$target_path" "$symlink_path"
        echo -e "${GREEN}✓ $cmd_name符号链接创建完成${NC}"
    else
        echo -e "${YELLOW}⚠ $cmd_name可执行文件未找到${NC}"
        return 1
    fi
    return 0
}

# 尝试创建各个命令的符号链接
create_symlink "claude"
create_symlink "switch-claude"

# 对于scl，先尝试直接创建，如果失败则尝试作为switch-claude的别名
if ! create_symlink "scl"; then
    # 检查switch-claude是否已经创建成功
    if [ -f "/usr/local/bin/switch-claude" ]; then
        sudo ln -sf /usr/local/bin/switch-claude /usr/local/bin/scl
        echo -e "${GREEN}✓ scl符号链接创建完成（作为switch-claude的别名）${NC}"
    fi
fi

create_symlink "ccc"

echo "" 

# 步骤6: 重新加载配置 
echo -e "${BLUE}[6/7] 重新加载配置...${NC}" 
source ~/.bashrc 
echo -e "${GREEN}✓ 配置已重新加载${NC}" 
echo "" 

# 步骤7: 验证修复结果 
echo -e "${BLUE}[7/7] 验证修复结果...${NC}" 

if command -v claude &> /dev/null; then 
    echo -e "${GREEN}✓ claude命令已可用${NC}" 
else 
    echo -e "${RED}✗ claude命令仍然不可用${NC}" 
fi 

if command -v scl &> /dev/null; then 
    echo -e "${GREEN}✓ scl命令已可用${NC}" 
else
    echo -e "${RED}✗ scl命令仍然不可用${NC}"
fi 

if command -v switch-claude &> /dev/null; then 
    echo -e "${GREEN}✓ switch-claude命令已可用${NC}" 
else
    echo -e "${RED}✗ switch-claude命令仍然不可用${NC}"
fi 

if command -v ccc &> /dev/null; then 
    echo -e "${GREEN}✓ ccc命令已可用${NC}" 
else
    echo -e "${RED}✗ ccc命令仍然不可用${NC}"
fi 

echo "" 
echo -e "${GREEN}🎉 路径修复完成！${NC}" 
echo "" 
echo "📋 可用命令列表：" 
echo "  claude          - Claude Code主命令" 
echo "  switch-claude   - 完整Provider切换命令" 
echo "  scl             - 快捷切换命令" 
echo "  ccc             - 另一个快捷命令" 
echo "" 
echo "🚀 使用示例：" 
echo "  1. claude --version          # 查看Claude版本" 
echo "  2. scl --list                # 列出所有Provider" 
echo "  3. switch-claude --help      # 查看完整帮助" 
echo "" 
echo -e "${YELLOW}💡 重要提示：${NC}" 
echo "  如果某些命令仍然无法识别，请尝试：" 
echo "  - 重新启动终端" 
echo "  - 或者运行: source ~/.bashrc" 
echo "  - 确保已正确安装相应的npm包" 
echo "" 
echo -e "${GREEN}✅ 修复完成！现在可以正常使用claude和scl命令了。${NC}"