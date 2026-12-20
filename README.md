# Java 指针分析：上下文选择的精度与成本

《Java 指针分析中的选择性上下文敏感技术：研究综述与实验评估》的实验材料。分析器为 [Tai-e 0.5.4](https://github.com/pascal-lab/Tai-e/releases/tag/v0.5.4)，不需要自行编译框架。原始测量、逐方法结果以及重绘脚本都在本仓库中。

## 复现入口

```bash
git clone https://github.com/yangyuchenhahaha/java-pta-study.git
cd java-pta-study
./run.sh --plot-only  # 用已有数据重算表格和 SVG，只需 Python，不访问网络
./run.sh --quick      # 下载分析器与被分析的类库，编译并验证 10 个微型片段
./run.sh --full       # 微型测试、全部真实程序、补充诊断与汇总
```

实测平台是 Linux x86-64。完整测量需要 Bash、Python 3.6+（仅标准库）、JDK 17（包含 `javac`）、curl、GNU coreutils 的 `timeout` 和 `/usr/bin/time`（GNU time）。例如 Debian 12：

```bash
sudo apt-get install openjdk-17-jdk-headless python3 curl time coreutils
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
./run.sh --quick
```

如 JDK 17 装在其他位置，请把 `JAVA_HOME` 指向其根目录；未设置时使用 `/usr/bin/java` 和 `/usr/bin/javac`。运行于项目根目录；脚本使用相对路径。快速模式应打印 13 个 `ok`，额外目标总数中 CI=20、C1=10、O1=14、O2=10、C1H1=4。`probe` 断言或预期类型包含关系失败会使复现中止。

完整模式默认串行，建议至少 8 GiB 可用内存及 2 GiB 可用磁盘。单机串行可能需要数小时。论文使用 `JOBS=16 ./run.sh --full`（约 250 GiB 主存的共享服务器）；每个工作进程最多使用 4 GiB Java 堆，另有堆外开销。机器较小时请相应减少并发数。并发、文件缓存、JDK 构建版本及其他负载都会影响耗时和超时数量。重复运行生成独立的 `local-results-日期-时间/`，不会覆盖 `results/`。临时控制台日志留在 `cache/logs/raw/`，下次实测可能覆盖同名日志。

## 测试集和参数

- `Cases.java` 是原始微型测试集。`box/generic` 比较独立容器，`single` 复用接收者，`direct/wrapped` 比较静态转发深度，`dispatch` 比较接口分派，`recursion` 检查递归合流，`factory/nested/shared` 改变分配上下文。每个探针的左、右对象应分别为 `Cases$A` 和 `Cases$B`。分析器查询调用者的两个实参。使用 `--release 8` 编译测试，隐式入口仅在此层关闭。
- 真实输入使用 [PASCAL java-benchmarks 的固定快照](https://github.com/pascal-lab/java-benchmarks/tree/4707f82f173659d3fd47d1e0d981a7255c5659db)，包含 JRE 6u45 的分析类库以及 DaCapo 2006 的 antlr、bloat、chart、fop、luindex、lusearch、pmd、xalan。每项使用应用 jar、依赖 jar、反射日志和 `Harness` 入口。静态分析不执行这些应用。`setup.py` 获取依赖，按 `inputs.sha256` 逐项校验；第三方材料的授权以各自上游为准。离线机器可预先填充 `cache/`，文件名与清单第二列一致。校验失败时请删除对应的缓存文件后重新下载。
- `run.py` 的 `POLICIES` 是完整参数表。CI、C1、O1、T2、O2 分别是 CI、1-call、1-obj、2-type、2-obj-1h，Z 为 Zipper + 2-obj-1h，S1、S10、S30 为 Scaler 的 1、10、30 百万预算档。`ABLATIONS` 是四个只用于微型程序的消融配置，H 后数字为堆深度。
- 每个程序配置一个 JVM，`-Xmx4g -XX:ActiveProcessorCount=3`。真实程序按种子 417 逐轮洗牌，预运行 1 轮、正式 5 轮。`timeout -k 3s 80` 在 80 秒请求退出，宽限期后强制终止。`Inspect.java` 与 `inspect_choices.py` 在独立 CI 结果上诊断选择器，诊断不计入计时样本。

## 原始数据和论文图表

|文件|含义|
|---|---|
|`results/environment.json`|主实验运行时、硬件与选项。补充组参数见 `ABLATIONS`。|
|`results/raw/程序-策略-轮次.json`|0 为预运行，1–5 为正式轮；微型测试只运行第 1 轮。记录单调时钟秒数、峰值 RSS（KiB）、退出码、状态；成功时记录可达应用方法数 `app`、全局可达方法数 `reach`、上下文方法对数 `contexts`、分阶段求解时间 `solver_s`。|
|`results/raw/程序-策略-轮次.gz`|成功运行导出的制表符分隔文本，无表头。依次为方法签名、引用变量数、投影关系数、Poly、Cast、空集合数。只读取对应 JSON 状态为 `ok` 的文件。|
|`results/micro.csv`|表 4、表 5 的逐片段额外目标数；0 为左右均精确。|
|`results/summary.csv`|每个程序与策略一行。`n` 为正式成功数；`timeouts` 为退出码 124，`killed` 为宽限期后退出码 137（原始状态 `failed`），`oom` 为明确报告内存不足。强制终止的 RSS 可能仅含外层命令，失败任务的 RSS 和时间均不计入中位数。|
|`results/time.svg`、`paired.svg`、`retention.svg`|完成率与时间矩阵；CI/O2/Z/S30 均五次完成的程序的时间与内存、收益保留率图。|
|`results/choices/*.tsv.gz`、`choices.csv`、`choices.svg`|各选择器对 CI 可达实例方法的决策表、分组计数和策略分布图。|

`Measure.java` 用 Tai-e API 导出投影结果。`report.py` 对每个基准在所有成功的正式轮之间按签名取应用方法交集（`common`），统计引用变量总数 `vars`、投影关系 `pts`、多态调用点 `poly`、未证安全转换 `fail` 和空集合 `empty`；`apts=pts/vars`。`variants` 是重复测量中这些总量的不同组合数。`time`、`rss`（MiB）及指标取成功轮中位数，`q1/q3` 是五次均成功时第二、第四个时间顺序统计量。`pre/solver` 是 Tai-e 日志中的预分析/最后求解阶段秒数，二者之和不包括选择和启动等开销。`R_*` 是 `(CI−候选)/(CI−O2)×100`，分母为零或配对不完整时留空。`speed` 是 `时间(O2)/时间(候选)`，`saving` 是相对 O2 的 RSS 节省百分比。部分完成的行只供诊断。

例如，先执行完整模式以获取 jar，再核对论文中 `luindex` 的 `writeDoc` 两处类型转换：

```bash
javap -p -c -classpath cache/dacapo-2006/luindex.jar org.apache.lucene.index.TermVectorsWriter
python3 -c 'import gzip; print([s for s in gzip.open("results/raw/luindex-Z-1.gz","rt") if "TermVectorsWriter: void writeDoc" in s])'
```

## 相关工作

[Tai-e (ISSTA 2023)](https://doi.org/10.1145/3597926.3598120) · [Zipper (OOPSLA 2018)](https://doi.org/10.1145/3276511) · [Scaler (ESEC/FSE 2018)](https://doi.org/10.1145/3236024.3236041) · [DaCapo (OOPSLA 2006)](https://doi.org/10.1145/1167515.1167488)
