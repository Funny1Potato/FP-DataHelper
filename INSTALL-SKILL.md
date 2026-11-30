# FP-DataHelper Skill 安装指南

本指南供能访问本地文件并运行终端命令的 Agent 使用。将 `fp-datahelper` 安装到当前 Agent 的用户级技能目录后，同一用户可在该 Agent 的各个本地工作项目中调用它。

## 定位项目和技能目录

1. 优先复用一份各工作项目都能访问的完整 FP-DataHelper 副本。确认根目录包含 `fp_datahelper_cli.py`、`Methods/`、`scripts/install_skill.py` 和 `skills/fp-datahelper/SKILL.md`。需要下载或克隆时，将程序放在长期保留的位置，例如用户主目录下的 `Apps/FP-DataHelper`。[FP-DataHelper 仓库](https://github.com/Funny1Potato/FP-DataHelper)
2. 按当前 Agent 的文档或配置找到它会在各工作项目中扫描的**用户级技能目录**。将这个父目录传给安装脚本，脚本会创建 `fp-datahelper`，并记录程序和解释器的绝对路径。如果当前 Agent 只支持项目级技能，告知用户它的可用范围，再按需要安装到项目级目录。只需要在当前会话使用时，也可直接读取项目里的 `skills/fp-datahelper/SKILL.md`，按说明调用终端程序。

## 安装

已有 Python 3.10 或更新版本时，在项目根目录操作。如果缺少 `Requirement.txt` 中的依赖，先用选定的解释器安装依赖。

```text
python -m pip install -r Requirement.txt
```

用同一个解释器执行安装脚本。

```text
python scripts/install_skill.py --skills-dir "当前 Agent 的用户级技能目录"
```

Windows x64 没有可用 Python 时，在项目根目录运行 PowerShell 安装命令。

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install_skill.ps1 -SkillsDir "当前 Agent 的用户级技能目录"
```

该脚本会复用完整包内置或已准备好的运行时。首次需要下载时，它会校验官方 Windows 完整包（约 122 MiB），并将运行时放在项目的 `output/skill-runtime/`。已有相同的 ZIP 时可用 `-RuntimeZip "完整包路径"`。也可以解压完整包，直接用包内 `python-3.10.11-embed-amd64\python.exe` 运行当前项目的 `scripts/install_skill.py`。[运行时来源](https://github.com/Funny1Potato/FP-DataHelper/releases/tag/0.3.1)

macOS 或 Linux 缺少 Python 3.10 或更新版本时，先通过该系统的包管理器或已有的运行环境准备解释器，再按上面的 Python 安装步骤操作。也可在项目内运行 `python -m venv .venv` 创建虚拟环境，然后使用虚拟环境中的解释器安装依赖并运行安装脚本。

更新 Skill，或改变程序或解释器的位置后，使用现有程序和解释器对原技能目录重新执行安装命令，以刷新记录的路径。已有项目级安装时，可使用用户级技能目录重新安装，使 Skill 在其他工作项目中也能被发现。

## 验证并交付

1. 验证用户级安装时，在另一个工作项目中打开新会话。只支持项目级安装时，在对应工作项目中验证。确认 Agent 的技能清单出现 `fp-datahelper`。如果没有技能清单，用当前 Agent 支持的方式按名称调用，确认它能从安装目录加载该 Skill。找不到时，按该 Agent 的文档核对安装位置及技能加载方式。
2. 在这个工作项目的目录中验证样例。从已安装的 `fp-datahelper` 目录读取 `python-path.txt` 和 `app-path.txt`，用记录的绝对路径替换下方的 Python 和程序目录。PowerShell 中调用带引号的 Python 路径时，在命令前加 `&`。确认标准输出 JSON 中的 `output_file` 指向当前工作项目 `output/skill-check` 中实际生成的 Excel 工作簿。

   ```text
   "<Python 绝对路径>" "<程序目录>/fp_datahelper_cli.py" sort --input "<程序目录>/example.xlsx" --rt-tolerance 0.5 --output-dir output/skill-check
   ```

两项验证通过后，告诉用户 Skill 的可用范围，并说明可以直接给出 Excel 文件和想得到的结果。只确认了其中一项时，说明另一项仍待验证。
