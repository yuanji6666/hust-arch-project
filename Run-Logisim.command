#!/bin/bash
# Mac launcher. Double-click, or drop a .circ file onto this script.
set -euo pipefail
cd "$(dirname "$0")"

JAVA=""
if [ -x "$HOME/Library/Java/temurin-17.jdk/Contents/Home/bin/java" ]; then
  JAVA="$HOME/Library/Java/temurin-17.jdk/Contents/Home/bin/java"
elif /usr/libexec/java_home -v 17 >/dev/null 2>&1; then
  JAVA="$(/usr/libexec/java_home -v 17)/bin/java"
fi

if [ -z "$JAVA" ]; then
  echo "[ERROR] 找不到 JDK 17。"
  echo "        期望路径: \$HOME/Library/Java/temurin-17.jdk"
  echo "        或先安装: brew install --cask temurin@17"
  read -r -p "按回车关闭..."
  exit 1
fi

if [ ! -f logisim.jar ]; then
  echo "[ERROR] 项目根目录没有 logisim.jar"
  read -r -p "按回车关闭..."
  exit 1
fi

exec "$JAVA" -jar logisim.jar "$@"
