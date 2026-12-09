# 贪吃蛇

这是课设演示。蛇的每一步都是 `circuits/cpu21-riscv.circ` 里那颗单周期 RISC-V 在执行指令，不是单独搭的门电路。

`demo/snake/snake.circ` 里的 CPU 是那颗单周期 CPU 的一份副本，上面只多了液晶和四个方向键。主电路名字叫 **贪吃蛇**。课上要交的原文件没有改。

画面在左上方的彩色液晶里：亮绿是蛇头，深绿是身子，红块是食物。蛇先不动，按下方向才会走。

## Windows

需要 JDK 17，以及项目根目录里的三个文件（这三个不进 git，从课设资料包拿）：

- `logisim.jar`
- `cs3410.jar`
- `riscv-probe.jar`

启动器会把工作目录固定在项目根目录，所以库文件放在根目录即可，不必再复制到 `demo/snake/`。

两种开法，任选一种：

1. 把 `demo\snake\snake.circ` 拖到 `Run-Logisim.cmd` 上。
2. 双击 `Run-Logisim.cmd`，菜单「文件 → 打开」，选 `demo\snake\snake.circ`。

`Run-Logisim.cmd` 找 Java 的顺序：

1. `C:\Program Files\Eclipse Adoptium\jdk-17.0.20.101-hotspot\bin\javaw.exe`
2. `%JAVA_HOME%\bin\javaw.exe`
3. PATH 里的 `javaw`

没有 Java 时，安装 Eclipse Temurin JDK 17：<https://adoptium.net/temurin/releases/?version=17>

弹出 “couldn't connect to the URL” 是 Logisim 在检查更新，关掉即可。若弹出「缺失库文件」，说明根目录没有上面两个课程 jar。

## Mac

在项目根目录：

```bash
# 把 demo/snake/snake.circ 拖到 Run-Logisim.command 上
# 或：
export JAVA_HOME="$HOME/Library/Java/temurin-17.jdk/Contents/Home"
"$JAVA_HOME/bin/java" -jar logisim.jar demo/snake/snake.circ
```

## 怎么玩

Windows 和 Mac 的菜单一样，快捷键分别是 Ctrl 和 ⌘。

1. 左边电路列表停在 **贪吃蛇**。双击 CPU 小方块会钻进电路内部，液晶就不见了，再点左边的「贪吃蛇」回来。
2. 点工具栏最左边的手指。
3. 菜单「仿真 → 节拍频率」选 **512 Hz**。文件不保存频率，默认 1 Hz，画面会像卡住。
4. 「仿真 → 复位」（Ctrl+R / ⌘R），再「仿真 → 启用时钟」（Ctrl+K / ⌘K）。
5. 等一两秒。蛇画出来之后，按屏幕下面的方向键。字写在每组正中间那一颗上，旁边的空按钮也算。
6. 吃到食物，蛇变长，右边数码管加 1。撞墙或咬到自己，整条蛇变成暗红色并停住。再复位重来。

频率一定要在按下启用时钟之前选好。选晚了，这一轮仍按 1 Hz 走。
