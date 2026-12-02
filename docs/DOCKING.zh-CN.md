# 制备、对接与位姿交接

[English](DOCKING.md) · **简体中文**

中英文同步于 2026-12-02。[CPU 参考流程验证提交](https://github.com/LuciferBioLab/docking-gromacs-tutorial/commit/d139618900e79f0dc186d3bb64fbe5be4cc25914)。

[仓库首页](../README.zh-CN.md#contents)

<a name="docking"></a>

## 03. receptor（受体）与配体制备

- **输入** 经审核的蛋白 PDB 和配体 SDF
- **输出** 输出 receptor（受体）及配体 PDBQT
- **失败时的操作** 结构或质子化存疑时先停止

新建 Linux 工作目录时使用下面的命令。若已按[本地输入章节](#local-inputs)建立项目，只在对应的项目目录执行最后一行。

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
mkdir -p "$HOME/docking-md-workshop"
cd "$HOME/docking-md-workshop"
mkdir -p input ligands/pdbqt dock qc md
```

<a name="local-inputs"></a>

### 从现有文件开始

在新的项目工作目录中打开 PowerShell，分别填写原始 PDB 和 SDF 的绝对路径。下例只复制指定文件，副本使用本教程的统一文件名。PowerShell 用于导入，后续标为 Bash 的命令在 WSL 或 Linux 中执行。已在 Linux 中工作时，直接把指定文件复制到项目的 `input/`，使用相同文件名。 [Microsoft WSL filesystem guidance](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

<details>
<summary>PowerShell 导入示例</summary>

**环境：** `PowerShell`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```powershell
$Protein = 'C:\path\to\protein.pdb'
$Ligand  = 'C:\path\to\ligand.sdf'

if (!(Test-Path -LiteralPath $Protein -PathType Leaf) -or
    !(Test-Path -LiteralPath $Ligand -PathType Leaf)) {
    throw 'Check the two input file paths.'
}

$InputDir = Join-Path (Get-Location).Path 'input'
$ProteinCopy = Join-Path $InputDir 'protein_raw.pdb'
$LigandCopy = Join-Path $InputDir 'ligand_raw.sdf'
if ((Test-Path -LiteralPath $ProteinCopy) -or (Test-Path -LiteralPath $LigandCopy)) {
    throw 'The input directory already has a staged file. Use a fresh project directory.'
}

New-Item -ItemType Directory -Force -Path $InputDir -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath $Protein -Destination $ProteinCopy -ErrorAction Stop
Copy-Item -LiteralPath $Ligand -Destination $LigandCopy -ErrorAction Stop
wsl pwd
```

`wsl pwd` 用来确认 WSL 中当前目录对应的路径。在该目录核对两个副本。若后续将项目移到 Linux 文件系统，重新核对工作目录和输入路径。

</details>

| 原始输入 | 进入下一步的条件 |
| --- | --- |
| `input/protein_raw.pdb` | 核对组装、链、口袋、非标准成分及缺失区域。之后分别准备 MD 用的 `protein.pdb` 和对接用的 `receptorH.pdb`。 |
| `input/ligand_raw.sdf`，2D | 先确定 bond order（键级）、手性和微观状态，再生成 3D 构象及显式氢，供 Meeko 制备。 |
| `input/ligand_raw.sdf`，3D | 审核坐标、显式氢、化学状态和记录号。合格的单条记录可直接用于配体制备。 |

[Ligand input requirements](https://meeko.readthedocs.io/en/develop/lig_prep_basic.html) · [复杂结构审核](TROUBLESHOOTING.zh-CN.md#complex-systems)

| 输入 | 准备要求 |
| --- | --- |
| `input/protein.pdb` | 准备供 MD 使用的蛋白，确认生物学装配、链、替代构象、缺失残基和 heavy atom（重原子）、二硫键、端基以及 His 状态。保留原始结构、PDB ID 和取舍依据。 |
| `input/receptorH.pdb` | 使用同一 receptor（受体）坐标系和已审查的质子化假设，提供适合 Meeko 的 receptor（受体）。逐个审查水、离子和辅因子对口袋的作用。 |
| `input/ligand_raw.sdf` | 获取有明确 bond order（键级）、手性和身份的小分子记录。记录 CID 或其他来源、pH 假设和每个候选的整数净电荷。 |
| `dock/box.txt` | 根据共晶配体或其他口袋证据确定搜索盒，目视确认它覆盖预期区域。中心和三个边长均以 Å 计。每个 receptor（受体）或不同口袋应保留自己的配置。 |

来源与命令参考 · [RCSB PDB](https://www.rcsb.org/) · [PubChem](https://pubchem.ncbi.nlm.nih.gov/) · [Meeko receptor options](https://meeko.readthedocs.io/en/develop/rec_cli_options.html) · [Molscrub CLI](https://molscrub.readthedocs.io/en/latest/cli.html)

**receptor（受体）分两份处理** 从同一份源结构确定链、altloc、缺失部分、口袋水和所需辅助成分。可用开源 PyMOL 查看和选择链，保存经审核的 `input/protein.pdb`。为 `input/receptorH.pdb` 确定氢与 protonation state（质子化状态）后，用 Meeko 制备 receptor（受体） PDBQT。已有 AutoDockTools 的读者可用它辅助加氢、查看旧 GPF 或准备对接 receptor（受体），但应逐项复核化学状态和盒范围。MD 仍从经审核的蛋白 PDB 用 `pdb2gmx` 生成 topology（拓扑）。 [Meeko receptor preparation](https://meeko.readthedocs.io/en/develop/rec_cli_options.html) · [Scripps AutoDock Suite](https://ccsb.scripps.edu/autodocksuite/)

下例从 Molscrub 输出中选第 1 条作为候选。按实际审核结果替换记录号。若已有确认过的带显式氢、单记录 3D SDF，可直接将其保存为 `ligands/state001.sdf`。为不同化学状态使用独立 ID。

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
conda activate docktools
scrub.py input/ligand_raw.sdf -o ligands/candidates.sdf --ph 7.4
obabel ligands/candidates.sdf -ocan
obabel ligands/candidates.sdf -f 1 -l 1 -O ligands/state001.sdf
```

**用 RDKit 检查候选** 命令块在已激活的 `docktools` 中执行。进入 Python 后读入所选 SDF，核对手性、整数净电荷、显式氢和 3D 标记。若读取失败或结构与预期不符，回到候选选择。退出 Python 后再调用 Meeko。 [RDKit Python guide](https://www.rdkit.org/docs/GettingStartedInPython.html)

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
python
```

```python
from rdkit import Chem

candidate = Chem.SDMolSupplier("ligands/state001.sdf", removeHs=False)[0]
Chem.MolToSmiles(Chem.RemoveHs(candidate), isomericSmiles=True)
Chem.GetFormalCharge(candidate)
sum(atom.GetAtomicNum() == 1 for atom in candidate.GetAtoms())
candidate.GetConformer().Is3D()
exit()
```

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

将 `tutorial_root` 设为教程仓库的绝对路径，其余命令在对接项目目录运行。步骤 04–07 的检查沿用此变量。Meeko 导出的制备后受体 PDB 记录对接所用的组氨酸环氢。若与输入不一致，在运行 Vina 前复核，并把制备后 PDB 与 PDBQT 和日志一同归档。输入组氨酸应有明确的加氢方案，且已处理替代构象。[MD 前组氨酸交接](SYSTEM_SETUP.zh-CN.md#histidine-handoff)

```bash
tutorial_root='/path/to/docking-gromacs-tutorial'
mk_prepare_receptor.py --read_pdb input/receptorH.pdb -o dock/receptor -p \
  --write_pdb dock/receptor_prepared.pdb &&
  python "$tutorial_root/scripts/check_histidines.py" input/receptorH.pdb dock/receptor_prepared.pdb &&
  mk_prepare_ligand.py -i ligands/state001.sdf -o ligands/pdbqt/state001.pdbqt &&
  sha256sum input/* > qc/input_sha256.txt
```

将下列六项保存为 `dock/box.txt`，把示例值替换为自己测定的中心与尺寸。旧 AutoGrid 参数中的网格间隔数乘间距才得到 Å。对于无已知口袋的结构，可另建探索性搜索盒并检查采样收敛和口袋证据。

下面是公开 1IEP 搜索盒的数值，单位 Å。使用其他受体时，应核对并替换全部六个值。

```ini
center_x = 15.190
center_y = 53.903
center_z = 16.917
size_x = 20.0
size_y = 20.0
size_z = 20.0
```

**验收** 核对 SDF 记录、显式氢、手性、bond order（键级）和净电荷。配体 PDBQT 应保留 Meeko 写入的化学映射信息。receptor（受体）文件、参考配体和搜索盒应在同一坐标系中。 [Meeko documentation](https://meeko.readthedocs.io/) · [Open Babel CLI](https://openbabel.org/docs/Command-line_tools/babel.html)

**结构与化学核对** 实验结构使用 wwPDB 验证报告复核质量，配体标识可用化学组分字典核对。 [wwPDB validation reports](https://www.wwpdb.org/validation/validation-reports) · [Chemical Component Dictionary](https://www.wwpdb.org/data/ccd)

**局部筛选、盲对接和复筛** 有共晶或可靠位点时，优先用局部盒并用重对接验收。无已知口袋时，用单独的探索性盒（如 `dock/box_blind.txt`）记录范围、种子和搜索力度，检查候选是否集中在有结构依据的口袋，再为候选口袋新建局部盒和输出目录进行复筛。保留不同盒的独立结果。旧 GPF 可用 `grep -E '^(npts|spacing|gridcenter)[[:space:]]' receptor.gpf` 查字段。例如 `npts 60 60 60` 和 `spacing 0.375` 对应三边各 22.5 Å。若 `gridcenter` 为 `auto`，应重新核实真实中心再填写。 [Vina FAQ](https://autodock-vina.readthedocs.io/en/latest/faq.html)

<a name="batch-docking"></a>

## 04. CPU 与 GPU 批量对接

- **输入** PDBQT、对接盒和清单
- **输出** 输出已打分的对接位姿（docking pose）和日志
- **失败时的操作** 续跑前检查失败条目

各引擎使用步骤 03 的 receptor（受体）PDBQT、配体 PDBQT 和搜索盒。为每个筛选条件保留独立目录。可逐个调用 Meeko 生成配体 PDBQT，或用 `--multimol_outdir` 处理已审核的多记录 SDF。保留候选 ID 与原始 SDF 的对应表，并检查重名和漏项。<sup>[7](REFERENCES.zh-CN.md#ref-7)</sup> [Meeko ligand CLI](https://meeko.readthedocs.io/en/develop/lig_cli_options.html)

### A. CPU · AutoDock Vina

先跑一个已审核配体，核对日志和对接位姿后再开始批量筛选。

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

若 Vina 返回错误，先查看日志，再用新的输出目录重试。

```bash
conda activate docktools &&
mkdir dock/cpu_single_202601 &&
  vina --receptor dock/receptor.pdbqt --ligand ligands/pdbqt/state001.pdbqt  --config dock/box.txt --scoring vina --cpu 4 --exhaustiveness 32  --num_modes 20 --seed 202601 --out dock/cpu_single_202601/state001_out.pdbqt  > dock/cpu_single_202601/vina.log 2>&1 &&
  tail -20 dock/cpu_single_202601/vina.log &&
  grep -E '^MODEL|^REMARK VINA RESULT' dock/cpu_single_202601/state001_out.pdbqt
```

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
(
  set -euo pipefail
  shopt -s nullglob
  ligands=(ligands/pdbqt/*.pdbqt)
  if (( ${#ligands[@]} == 0 )); then
    echo 'No input PDBQT files.' >&2
    exit 1
  fi
  for ligand in "${ligands[@]}"; do
    test -f "$ligand" || { printf 'Input is not a file: %s\n' "$ligand" >&2; exit 1; }
  done
  job=dock/cpu_batch_202601
  mkdir "$job"
  vina --receptor dock/receptor.pdbqt --batch "${ligands[@]}" \
    --config dock/box.txt --scoring vina --cpu 4 --exhaustiveness 32 \
    --num_modes 20 --seed 202601 --dir "$job" > "$job/vina.log" 2>&1
  python "${tutorial_root:?Set the absolute tutorial checkout path}/scripts/vina_checks.py" \
    batch ligands/pdbqt "$job"
)
```

`--batch` 针对同一 receptor（受体）逐个处理配体，`--cpu 4` 控制一次 Vina 进程的线程数。拆分大库后可在 CPU 配额内并行运行多个独立批次。多个 receptor（受体）分别使用各自的搜索盒。 [Vina native batch mode](https://autodock-vina.readthedocs.io/en/latest/docking_in_batch.html)

Vina 1.2.7 可跳过解析失败的配体，整个进程仍可能返回 0。检查脚本比对输入输出数量、逐个对应 `<输入名>_out.pdbqt`，并验证带评分的完整 MODEL 记录。失败时先查 `vina.log` 中第一条失败配体，再在新目录重试。[Vina 1.2.7 批处理源码](https://github.com/forlilab/AutoDock-Vina/blob/v1.2.7/src/main/main.cpp)

#### Windows 原生 Vina 与 WSL2 文件交接

如果使用 WSL Bash 做准备、原生 Windows 运行 Vina，先把必要的对接文件复制到 Windows 用户目录。替换 `YOUR_WINDOWS_USER`，在 WSL 项目根目录执行。原始 SDF 和 receptor（受体）供 MD 使用的 PDB 留在 WSL 项目中。Windows 盘在这里只用于交接。 [Microsoft WSL filesystems](https://learn.microsoft.com/windows/wsl/filesystems)

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
win_user='YOUR_WINDOWS_USER'
win_job="/mnt/c/Users/$win_user/MD_exchange/target01"
mkdir -p "/mnt/c/Users/$win_user/MD_exchange"
mkdir "$win_job" &&
  mkdir -p "$win_job/dock" "$win_job/ligands/pdbqt" &&
  cp dock/receptor.pdbqt dock/box.txt "$win_job/dock/" &&
  cp ligands/pdbqt/*.pdbqt "$win_job/ligands/pdbqt/"
```

在 Windows PowerShell 进入交接目录。示例假定官方可执行文件放在该目录并命名为 `vina.exe`。如已安装在其他位置，将 `$Vina` 改为完整路径。以下代码在执行这次 Windows 批处理的同一个 PowerShell 会话中运行。 [Official Windows batch instructions](https://autodock-vina.readthedocs.io/en/latest/docking_in_batch.html)

**环境：** `PowerShell`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```powershell
Set-Location -LiteralPath (Join-Path $env:USERPROFILE 'MD_exchange\target01') -ErrorAction Stop
$Vina = '.\vina.exe'
if (!(Test-Path -LiteralPath $Vina -PathType Leaf)) { throw 'Set $Vina to the Vina executable path.' }
& $Vina --version
if ($LASTEXITCODE -ne 0) { throw 'Vina version check failed.' }
$Ligands = @(Get-ChildItem '.\ligands\pdbqt' -Filter '*.pdbqt' -File |
    Sort-Object Name | Select-Object -ExpandProperty FullName)
if ($Ligands.Count -eq 0) { throw 'No ligand PDBQT files found' }
New-Item -ItemType Directory -Path '.\dock\cpu_batch_win_202601' -ErrorAction Stop
& $Vina --receptor .\dock\receptor.pdbqt --batch $Ligands --config .\dock\box.txt `
    --scoring vina --cpu 4 --exhaustiveness 32 --num_modes 20 --seed 202601 `
    --dir .\dock\cpu_batch_win_202601 > .\dock\cpu_batch_win_202601\vina.log 2>&1
if ($LASTEXITCODE -ne 0) { throw 'See the Vina log' }
$JobDir = '.\dock\cpu_batch_win_202601'
$OutputFiles = @(Get-ChildItem -LiteralPath $JobDir -Filter '*.pdbqt' -File)
if ($OutputFiles.Count -ne $Ligands.Count) {
    throw "Expected $($Ligands.Count) PDBQT outputs, found $($OutputFiles.Count). See vina.log."
}
foreach ($InputFile in $Ligands) {
    $Name = [IO.Path]::GetFileNameWithoutExtension($InputFile) + '_out.pdbqt'
    if (!(Test-Path -LiteralPath (Join-Path $JobDir $Name) -PathType Leaf)) {
        throw "Missing $Name. See vina.log."
    }
}
```

回到同一 WSL 项目根目录和 Bash 会话，复制这一批的完整输出，检查日志与候选姿态。若打开了新终端，先重新设定 `win_job`。在步骤 05 将 `pose_file` 设为实际复制回来的候选 PDBQT 路径；后续建系与轨迹都在 WSL 文件系统内运行。

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
test -d "$win_job/dock/cpu_batch_win_202601" &&
  test ! -e dock/cpu_batch_win_202601 &&
  cp -a "$win_job/dock/cpu_batch_win_202601" dock/ &&
  python "${tutorial_root:?Set the absolute tutorial checkout path}/scripts/vina_checks.py" \
    batch ligands/pdbqt dock/cpu_batch_win_202601 &&
  tail -20 dock/cpu_batch_win_202601/vina.log
```

### B. NVIDIA GPU · Uni-Dock CUDA

在 Linux 或 WSL2 的项目根目录执行。首次用 `--gpu_batch` 测一个配体。独立终端运行 `nvidia-smi -l 1` 可观察稍长测试的 GPU 使用情况。 [Uni-Dock CLI](https://github.com/dptech-corp/Uni-Dock/tree/main/unidock)

**环境：** `dockgpu`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
conda activate dockgpu && (
  set -euo pipefail
  job=dock/gpu_single_202601
  mkdir "$job"
  unidock --receptor dock/receptor.pdbqt --gpu_batch ligands/pdbqt/state001.pdbqt \
    --config dock/box.txt --scoring vina --search_mode balance --num_modes 20 \
    --seed 202601 --dir "$job" > "$job/unidock.log" 2>&1
  tail -25 "$job/unidock.log"
  find "$job" -maxdepth 1 -type f -name '*.pdbqt' -print
)
```

批量任务用 `--ligand_index` 读取清单。每行一个相对路径，使用无空格且唯一的文件名。先用小批代表性输入测量显存占用、耗时和输出完整性，再调整批次大小。

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
(
  set -euo pipefail
  mkdir dock/gpu_batch_202601
  find ligands/pdbqt -maxdepth 1 -type f -name '*.pdbqt' | LC_ALL=C sort > dock/gpu_batch_202601/ligands.txt
  test -s dock/gpu_batch_202601/ligands.txt
)
```

确认清单非空后运行。显存不足时用 `split -l 32 dock/gpu_batch_202601/ligands.txt dock/gpu_chunk_` 拆分清单。每次更换清单路径、日志和输出目录。

**环境：** `dockgpu`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
(
  set -euo pipefail
  set -o noclobber
  job=dock/gpu_batch_202601
  test -s "$job/ligands.txt"
  time unidock --receptor dock/receptor.pdbqt --ligand_index "$job/ligands.txt" \
    --config dock/box.txt --scoring vina --search_mode balance --num_modes 20 \
    --seed 202601 --dir "$job" > "$job/unidock.log" 2>&1
  wc -l "$job/ligands.txt"
  find "$job" -maxdepth 1 -type f -name '*.pdbqt' | wc -l
  tail -25 "$job/unidock.log"
)
```

`fast`、`balance`、`detail` 调整 Uni-Dock 的搜索力度。复筛可换种子或提高搜索力度，并使用新的输出目录。每个文件需有有效姿态和评分记录。按候选 ID 对照清单与输出，查日志中的 CUDA 或解析错误，单独记录未完成项。 [Uni-Dock modes and batch manifest](https://github.com/dptech-corp/Uni-Dock/blob/main/unidock/README.md)

上游 1.2.0 支持默认 30 × 30 × 30 Å 的搜索盒，网格间距为 0.375 Å。超出网格缓冲区的盒会被拒绝。宽范围搜索可记录每个相互重叠的子盒边界，确需使用完整大盒时选 CPU 路线。拆分配体清单只减少批次大小，各盒网格维持原设置。[Uni-Dock 1.2.0 更新记录](https://github.com/dptech-corp/Uni-Dock/blob/main/CHANGELOG.md#120---2026-06-11)

<a name="vina-gpu-opencl"></a>

### C. 可选 GPU 路线 · AutoDock-Vina-GPU 2.1（OpenCL）

按上游说明编译 AutoDock-Vina-GPU 2.1 变体，记录源码提交。Linux Bash 中将 `VINA_GPU_METHOD_DIR` 设为构建完成后的方法目录。若装有 `clinfo`，用 `clinfo -l` 核对 OpenCL 平台是否识别预期的 GPU。使用预编译内核时，确认设备对应的内核文件在 `opencl_binary_path` 所指目录中。原生 Windows 安装按上游 Windows 构建说明操作。<sup>[9](REFERENCES.zh-CN.md#ref-9)</sup> [Vina-GPU 2.1 上游仓库](https://github.com/DeltaGroupNJUPT/Vina-GPU-2.1)

完成步骤 03 后，在项目根目录使用此示例。其中一个经过核验的配体放入独立输入目录，每次运行新建目录。搜索盒的六个字段取自 `dock/box.txt`。`thread` 设置 GPU 并行搜索通道数。输出包括 `vinagpu.txt`、`vinagpu.log` 和 `poses/` 中的位姿。耗时以目标 GPU 的样本实测估算。

```bash
(
  set -euo pipefail
  method=$(cd -- "${VINA_GPU_METHOD_DIR:?Set the built Vina-GPU method directory}" && pwd)
  test -x "$method/AutoDock-Vina-GPU-2-1"
  test -s dock/receptor.pdbqt
  test -s dock/box.txt
  test -s ligands/pdbqt/state001.pdbqt
  job="$PWD/dock/vinagpu_single_202601"
  mkdir "$job"
  mkdir "$job/ligands"
  cp ligands/pdbqt/state001.pdbqt "$job/ligands/"
  {
    printf '%s\n' "receptor = $PWD/dock/receptor.pdbqt" \
      "ligand_directory = $job/ligands" "output_directory = $job/poses" \
      "opencl_binary_path = $method" 'thread = 8000' 'seed = 202601'
    grep -E '^[[:space:]]*(center|size)_[xyz][[:space:]]*=' dock/box.txt
  } > "$job/vinagpu.txt"
  (
    cd "$method"
    ./AutoDock-Vina-GPU-2-1 --config "$job/vinagpu.txt"
  ) > "$job/vinagpu.log" 2>&1
  test -s "$job/poses/state001_out.pdbqt"
  grep -E '^MODEL|^REMARK VINA RESULT' "$job/poses/state001_out.pdbqt"
)
```

用于批量对接时，输入目录只放经过核验且文件名不重复的 PDBQT 文件，逐一对照日志与预期输出。记录设备、引擎变体、通道数和种子。交接 MD 前按[步骤 05](#pose-handoff)核验化学结构和坐标。此路线已核对上游源码，尚未在本仓库用 GPU 实跑。

### 对接引擎基准比较

用相同输入、口袋和配体清单，记录引擎版本、评分函数、搜索参数、种子、CPU 线程或 GPU 型号、实耗时、成功配体数和峰值显存。用成功配体数除以墙钟时间计算吞吐。分别检查已知配体的重对接所得对接位姿、关键接触、候选排名和重复种子一致性。CPU 与 CUDA 引擎各自的搜索策略和参数定义有差异，原始分数保留在各自结果表中。<sup>[8](REFERENCES.zh-CN.md#ref-8)</sup>

Scripps AutoDock-GPU 支持 CUDA/OpenCL，采用 AutoDock4 路线和相应的亲和力图。<sup>[10](REFERENCES.zh-CN.md#ref-10)</sup> [Scripps AutoDock-GPU](https://github.com/forlilab/AutoDock-GPU)

### 候选复筛与对接位姿记录

用同一化学状态、receptor（受体）坐标和局部盒为候选重复对接。示例对 CPU 路线再用 `202602`、`202603` 重复步骤 04A 的单配体命令，替换 `--seed`、日志和目录。CUDA 路线可在 `balance` 下换种子检验稳定性，再用 `detail` 检查增加搜索力度后的结果。逐个对接位姿看口袋位置、空间冲突和参考接触，按可解释的 heavy atom（重原子） 对接位姿相似性分组；记录分组依据及进入 MD 的具体对接位姿。保留以下字段，另列失败项。

| 记录 | 字段 |
| --- | --- |
| 输入 | receptor（受体）链、盒配置、配体来源、SDF 记录 ID、净电荷 |
| 对接 | 引擎、版本、搜索力度、种子、输出文件和 MODEL 或 SDF 记录号、分数 |
| 筛选 | 重对接参考、构象分组、关键接触、被淘汰原因、入选对接位姿 |

<a name="pose-handoff"></a>

## 05. 对接位姿的两条 MD 交接路线

- **输入** 所选对接位姿及原始化学图
- **输出** 输出已核查 SDF/MOL2
- **失败时的操作** 映射不明时重对接

两条路线都交付 `lig_pose.sdf`。原始结构提供 bond order（键级）、formal charge（形式电荷）、protonation state（质子化状态）和手性，所选对接位姿提供原位 heavy atom（重原子）坐标。根据手头的结构文件选择恢复工具，再按需要选择对接设备。

**交接依据** Meeko 的软件论文说明 PDBQT 与分子图的互操作，Open Babel 文档提供后续格式转换命令。<sup>[1](REFERENCES.zh-CN.md#ref-1),[6](REFERENCES.zh-CN.md#ref-6)</sup> [Meeko paper](https://doi.org/10.1021/acs.jcim.5c02271) · [Open Babel CLI](https://openbabel.org/docs/Command-line_tools/babel.html) · [Open Babel paper](https://doi.org/10.1186/1758-2946-3-33)

| 路线 | 何时使用 | 如何恢复 |
| --- | --- | --- |
| **A · Meeko 保留映射 | 新项目，或结果仍含 Meeko 写入的 SMILES 与索引。 | Molscrub/RDKit → Meeko PDBQT → 对接 → `mk_export.py` 导出 SDF → RDKit 核对。 |
| **[B · 旧 ADT + SDF 模板](#legacy-adt-handoff)** | 已有旧 ADT 对接位姿，并保存了同一化学状态的原始 SDF。 | 选定 PDBQT MODEL → 核对一一映射 → RDKit 回填 heavy atom（重原子）坐标、补氢及核对 → SDF。 |

保留原始 SDF 和所选运行的输出。每套 force field（力场）、姿态和独立重复各用一个目录。以下示例选 AMBER + CPU 对接位姿。如选择 CHARMM，把 `ff_family=amber` 改为 `ff_family=charmm`。使用 GPU 对接位姿时，从步骤 04B 或 04C 的输出目录查找该配体的 PDBQT，把 `pose_file` 改成查到的实际路径。

将 `prepared_receptor` 设为对接制备时导出的对应 PDB。步骤 07 将用该文件逐一核对 MD 的组氨酸。

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

已有数据时，将 `protein_file`、`source_sdf` 和 `pose_file` 设为相互匹配的文件。Windows 或 GPU 输出使用步骤 04 实际列出的 PDBQT 路径。复制成功后才进入新重复目录。

```bash
conda activate docktools
ff_family=amber
protein_file=input/protein.pdb
prepared_receptor=dock/receptor_prepared.pdb
source_sdf=ligands/state001.sdf
pose_file=dock/cpu_single_202601/state001_out.pdbqt
run_dir="md/${ff_family}_state001_pose01_rep01"

test -s "$protein_file" && test -s "$prepared_receptor" && test -s "$source_sdf" && test -s "$pose_file" &&
  mkdir -p -- "$(dirname -- "$run_dir")" && mkdir -- "$run_dir" &&
  cp -- "$protein_file" "$run_dir/protein.pdb" &&
  cp -- "$prepared_receptor" "$run_dir/receptor_prepared.pdb" &&
  cp -- "$source_sdf" "$run_dir/state_original.sdf" &&
  cp -- "$pose_file" "$run_dir/selected_run.pdbqt" &&
  cd -- "$run_dir"
```

### A. 保留 Meeko 映射

对接前归档原始 SDF 及 Meeko 制备的配体 PDBQT。对接后检查输出的 `REMARK SMILES`、`REMARK SMILES IDX`，并核对 `REMARK H PARENT` 记录（如有）。 [Meeko export documentation](https://meeko.readthedocs.io/en/develop/export_usage.html)

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
awk '/^REMARK SMILES / && $3 != "IDX" {print; found=1; exit}
     END {if (!found) exit 1}' selected_run.pdbqt
grep -m 1 '^REMARK SMILES IDX ' selected_run.pdbqt
grep -m 1 '^REMARK H PARENT ' selected_run.pdbqt || true
```

先显示 Vina 的 MODEL 编号和评分。按评分交接时，脚本要求首个模型为 MODEL 1，且分数为所有完整 MODEL 中最低。并列时可取 MODEL 1。只导出核验后的单个模型，避免 SDF 编号错指位姿。若因结构依据选用另一位姿，添加 `--model` 和已核对的 MODEL 编号，并记录原因。以下命令适用于保留 Meeko 映射的 Vina 格式 PDBQT。旧 ADT 输出请走路线 B。

```bash
test ! -e lig_pose.sdf &&
  grep -E '^MODEL|^REMARK VINA RESULT:' selected_run.pdbqt &&
  python "${tutorial_root:?Set the absolute tutorial checkout path}/scripts/vina_checks.py" \
    pose selected_run.pdbqt --output selected_pose.pdbqt &&
  mk_export.py selected_pose.pdbqt -s lig_pose.sdf &&
  obabel state_original.sdf -ocan &&
  obabel lig_pose.sdf -ocan
```

**Uni-Dock 备选交接** 如果某个 Uni-Dock PDBQT 文件缺少 Meeko 化学映射，可用 Uni-Dock Tools 从原 SDF 准备 GPU 输入，然后以同一个 receptor（受体）和盒重新对接，取得有化学图的 SDF。这是补充路径，取得的是一次新对接的对接位姿。在步骤 05 的重复目录中开始，下面第一条命令会返回项目根目录。保留上面的 `run_dir` 变量。 [Uni-Dock Tools instructions](https://github.com/dptech-corp/Uni-Dock/blob/main/unidock_tools/README.md)

**环境：** `dockgpu`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
cd ../..
conda install -n dockgpu --override-channels -c conda-forge python=3.11 pip
conda activate dockgpu
python -m pip install 'git+https://github.com/dptech-corp/Uni-Dock.git@1.2.0#subdirectory=unidock_tools'
mkdir -p dock/gpu_sdfprep_202601 dock/gpu_sdf_202601
unidocktools ligandprep -l ligands/state001.sdf -sd dock/gpu_sdfprep_202601
find dock/gpu_sdfprep_202601 -maxdepth 1 -type f -name '*.sdf' -print
```

确认输出是所选的单一化学状态，再运行下面命令。检查输出只有一个配体的 SDF 文件（其内可以有多个对接位姿），再复制到当前重复目录。

**环境：** `dockgpu`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
unidock --receptor dock/receptor.pdbqt --gpu_batch dock/gpu_sdfprep_202601/*.sdf  --config dock/box.txt --scoring vina --search_mode balance --keep_nonpolar_H  --num_modes 20 --seed 202601 --dir dock/gpu_sdf_202601  > dock/gpu_sdf_202601/unidock.log 2>&1
find dock/gpu_sdf_202601 -maxdepth 1 -type f -name '*_out.sdf' -print
```

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
cp dock/gpu_sdf_202601/*_out.sdf "$run_dir/docked_poses.sdf"
cd "$run_dir"
conda activate docktools
obabel docked_poses.sdf -ocan
```

对 Uni-Dock 原生 SDF 备用路线，逐条核对 SDF 的评分和坐标，然后输入已核对的记录号（从 1 起）。前面的 Vina 评分断言用于对应的 PDBQT 格式，原生 SDF 在这里显式选择记录。

```bash
(
  set -e
  read -r -p 'Reviewed Uni-Dock SDF record number: ' record
  [[ $record =~ ^[1-9][0-9]*$ ]]
  test ! -e lig_pose.sdf
  obabel docked_poses.sdf -f "$record" -l "$record" -O lig_pose.sdf
  test -s lig_pose.sdf
  obabel state_original.sdf -ocan
  obabel lig_pose.sdf -ocan
)
```

<a name="legacy-adt-handoff"></a>

### B. 原始 SDF 模板恢复旧 ADT 对接位姿

把同一化学状态的原始 SDF 保存为 `state_original.sdf`，把旧 Vina 输出保存为 `selected_run.pdbqt`，放在本步骤的独立目录。利用原始 ADT 输入、原子名和制备记录核对一一映射，逐项确认 heavy atom（重原子）元素、连接和序号。仅凭元素相同或行顺序相同无法确认对应关系。模板、映射或手性无法确认时，回到 A 重新准备并对接。

下面以 MODEL 1 为例，按实际选择更改。输出各列是 PDBQT serial、三维坐标（Å）和 AutoDock 类型。如果输入是 AutoDock4 `.dlg`，先在对应工具中提取所选对接位姿。如果单一对接位姿没有 MODEL 标记，先确认文件只含所选对接位姿，再单独提取。

**环境：** `Bash`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
grep -E '^MODEL|^REMARK VINA RESULT' selected_run.pdbqt
model=1
awk -v model="$model" '
  $1 == "MODEL" { selected = ($2 == model); next }
  $1 == "ENDMDL" { selected = 0; next }
  selected && /^(ATOM  |HETATM)/ && $NF !~ /^(H|HD|HS)$/ {
    printf "%d\t%.3f\t%.3f\t%.3f\t%s\n",
      substr($0, 7, 5), substr($0, 31, 8), substr($0, 39, 8), substr($0, 47, 8), $NF
  }
' selected_run.pdbqt > pose_heavy.tsv
test -s pose_heavy.tsv && cat pose_heavy.tsv
```

将经核对的映射保存为 `atom_map.tsv`，每行两列，无表头。第一列是 RDKit 读入原始 SDF 并去普通氢后的 heavy atom（重原子）编号，**从 1 起**。第二列是该原子在所选 PDBQT MODEL 的 serial。用下列命令查看模板编号和元素。

**环境：** `docktools`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
conda activate docktools
python - <<'RDKIT'
from rdkit import Chem

template, = Chem.SDMolSupplier("state_original.sdf", removeHs=True)
for atom in template.GetAtoms():
    print(atom.GetIdx() + 1, atom.GetSymbol())
RDKIT
```

映射审核后运行。本例适用于常规有机小分子。RDKit 从模板复制化学图，回填对接 heavy atom（重原子）坐标后补氢。从三维构象重新感知的 stereochemistry（立体化学）要与模板一致。遇到断言报错时暂停并复核。 [RDKit stereochemistry API](https://www.rdkit.org/docs/source/rdkit.Chem.rdmolops.html#rdkit.Chem.rdmolops.AssignStereochemistryFrom3D)

**环境：** `docking-gromacs`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
python - <<'RDKIT'
from math import dist
from pathlib import Path
from rdkit import Chem

template, = Chem.SDMolSupplier("state_original.sdf", removeHs=True)
assert template is not None and all(a.GetAtomicNum() > 1 for a in template.GetAtoms())
mapped_rows = [line.split() for line in Path("atom_map.tsv").read_text().splitlines() if line.strip()]
pose_rows = [line.split() for line in Path("pose_heavy.tsv").read_text().splitlines() if line.strip()]
mapping = {int(idx) - 1: int(serial) for idx, serial in mapped_rows}
coords = {int(serial): (float(x), float(y), float(z)) for serial, x, y, z, _ in pose_rows}
assert len(mapped_rows) == len(mapping) == template.GetNumAtoms()
assert len(pose_rows) == len(coords) == len(mapping)
assert set(mapping) == set(range(template.GetNumAtoms()))
assert len(set(mapping.values())) == len(mapping) and set(mapping.values()) == set(coords)

pose = Chem.Mol(template)
conf = pose.GetConformer()
assert conf.Is3D()
for idx, serial in mapping.items():
    conf.SetAtomPosition(idx, coords[serial])

pose = Chem.AddHs(pose, addCoords=True)
perceived = Chem.Mol(pose)
Chem.AssignStereochemistryFrom3D(perceived, replaceExistingTags=True)
assert Chem.MolToSmiles(Chem.RemoveHs(perceived)) == Chem.MolToSmiles(template)
assert Chem.GetFormalCharge(pose) == Chem.GetFormalCharge(template)

with Chem.SDWriter("lig_pose.sdf") as writer:
    writer.write(pose)
saved, = Chem.SDMolSupplier("lig_pose.sdf", removeHs=False)
saved_conf = saved.GetConformer()
errors = []
for idx, serial in mapping.items():
    p = saved_conf.GetAtomPosition(idx)
    errors.append(dist((p.x, p.y, p.z), coords[serial]))
assert max(errors) <= 0.02, max(errors)
print(f"Maximum mapped heavy-atom position difference: {max(errors):.4f} Å")
RDKIT
```

`0.02 Å` 是这里校验文件写出与原位坐标的工程容差。归档原始 SDF、ADT 输入、MODEL 号和映射表，校验通过后再用 `lig_pose.sdf`。

### 对接位姿与化学结构验收

在已激活的 `docktools` 环境进入 Python，对照原始化学状态和恢复对接位姿。两条输出分别检查规范异构 SMILES 和净电荷。为比较化学图，RDKit 在内存中移除普通显式氢；用于参数化的原 SDF 文件保持显式氢与原位坐标。结果不同或分子读入失败时，先查明原因。

**环境：** `docking-gromacs`。**预期文件或核查依据：** 终端输出或下方命令指定的文件。耗时和磁盘规划见快速入门的分阶段表。

```bash
python
```

```python
from rdkit import Chem

source = Chem.SDMolSupplier("state_original.sdf")[0]
pose = Chem.SDMolSupplier("lig_pose.sdf")[0]
Chem.MolToSmiles(source, isomericSmiles=True) == Chem.MolToSmiles(pose, isomericSmiles=True)
Chem.GetFormalCharge(source) == Chem.GetFormalCharge(pose)
exit()
```

**验收** 用原始 SDF 与输出核对分子图、bond order（键级）、手性和整数净电荷。逐原子核对入选 MODEL 与 SDF 的 heavy atom（重原子）坐标。叠加时保留绝对坐标。原始对接位姿或化学身份无法确认时，回到路线 A 重新生成候选。通过后进入第 06 节参数化。 [Meeko export in the Vina tutorial](https://autodock-vina.readthedocs.io/en/latest/docking_basic.html#exporting-results-to-sdf)

[返回目录](../README.zh-CN.md#contents)

## 选择位姿交接与搜索配置

| 观察 | 路线 | 验收 |
| --- | --- | --- |
| 所选 PDBQT 模型含完整 Meeko SMILES 和原子索引元数据 | A：用 Meeko 映射导出 SDF | 核对化学图、立体化学、形式电荷和固定参考系坐标 |
| Meeko 元数据缺失或不一致 | B：原始 SDF 加经过核查的唯一原子映射 | 核对同样四项并保存映射表 |
| 映射不明确或化学核查失败 | 从原始微观状态重新制备并重对接 | 对新生成的对接位姿执行 A |

若安装的 Uni-Dock 1.2.0 支持，初筛用 `fast`，复筛用 `balance`，少量经审阅的候选用 `detail`。记录本机帮助、随机种子与搜索模式，筛选前用已知对接位姿校准。用[批次清单与续跑参数](../examples/README.md)和[对接盒模板](../config/box.template.txt)保存每个作业的文件。盲对接盒应覆盖计划搜索的 receptor（受体）区域，在 PyMOL 中核查，尺寸单位统一为 Å。
