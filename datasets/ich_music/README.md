# ICH / 中国传统乐器数据集规范

本目录存放非遗 / 中国传统乐器领域语料的约定、词表与种子样例。  
训练时沿用 ACE-Step 的「每曲三件套」布局，并强化乐器与曲风字段。

## 目录布局

```text
datasets/ich_music/
├── README.md                 # 本说明
├── schema.json               # 标注 JSON schema
├── instruments.json          # 乐器词表（与 acestep.ich 同步）
├── seed/                     # 种子集（小规模，先跑通管线）
│   ├── traditional/          # Tier-I 纯器乐
│   └── guofeng/              # Tier-II 国风有词
├── eval/                     # 固定评测 prompt 与听感维度
└── raw/                      # 可选：待清洗原始音频（本地，勿强依赖入库）
```

每首训练样本：

```text
seed/traditional/
├── gz_solo_01.wav            # 或 .mp3 / .flac
├── gz_solo_01.lyrics.txt     # 纯器乐写 [Instrumental]
└── gz_solo_01.json           # 元数据
```

## 语料分层

| Tier | `genre` | 说明 |
|------|---------|------|
| I | `traditional_instrumental` | 纯器乐独奏 / 重奏 / 合奏，无人声 |
| II | `guofeng_vocal` | 传统乐器主导 + 中文歌词，可含轻现编 |

## JSON 字段

必填 / 强烈建议字段见 `schema.json`。要点：

- `caption`：英文为主，乐器名使用稳定 token（`guzheng` / `erhu` / …）
- `instruments`：数组，**第一项为主奏**
- `is_instrumental`：与 `genre` 一致
- `texture`：`solo` / `duo` / `ensemble`
- `heritage_tag`：可选非遗项目名

禁止只写空标签如 `"Chinese style"`。必须写清主奏、织体，并声明是否含现代鼓组 / 电贝斯等污染项。

## Caption 生成

推荐用代码统一生成，避免手写漂移：

```powershell
cd F:\commercial\ACE-Step-1.5
uv run python -c "from acestep.ich import build_ich_caption; print(build_ich_caption(['guzheng','dizi'], genre='traditional_instrumental', texture='duo', mood='meditative'))"
```

## 种子集规模

第一阶段目标 **50–200** 首即可：跑通预处理 → `.pt`，并支撑 baseline 听感对比。  
无训练卡时仍应完成标注与预处理验证；全参 SFT 等云端 / 多卡到位后再训。

## 预处理（验证管线）

音频与标注齐备后（PowerShell）：

```powershell
cd F:\commercial\ACE-Step-1.5
uv run python train.py fixed `
  --preprocess `
  --audio-dir ./datasets/ich_music/seed/traditional `
  --tensor-output ./datasets/ich_music/tensors/traditional `
  --checkpoint-dir ./checkpoints `
  --model-variant turbo `
  --yes
```

> 预处理需要本地已下载的 ACE-Step 检查点；不需要训练卡即可做 Pass 规划，但 VAE 编码通常仍需 GPU。无 GPU 时先完成标注与 schema 校验。
