# Mathematics 投稿 LaTeX 格式

本目录为无人机车辆轨迹复接研究准备了一份英文 *Research Article* 写作骨架。主文件是 [main.tex](main.tex)，文献示例在 [references.bib](references.bib)。正文、作者和声明均有待替换的内容，参考文献示例使用实际的 UAVDT 基准论文。

依据 *Mathematics* 官方作者指南及 MDPI 于 **2026 年 12 月 15 日**更新的 **ACS LaTeX** 包。初投允许自由格式，但仍须提供期刊要求的内容并采用一致的引文格式。修回按期刊格式排版。 [Mathematics 作者指南](https://www.mdpi.com/journal/mathematics/instructions) · [MDPI LaTeX 指南](https://www.mdpi.com/authors/latex) · [官方 ACS ZIP](https://res.mdpi.com/data/MDPI_template_ACS.zip?v=20261215)

## 适用于本稿的格式

| 项目 | 设置或要求 |
| --- | --- |
| 文档类 | 期刊选项为 `mathematics`，研究论文用 `article`，初投用 `submit`。多人作者用 `moreauthors`，单作者改 `oneauthor`。最新版官方示例的类选项中没有 `pdftex`，编译器仍可用 pdfLaTeX。 |
| 首页 | 写标题、作者、单位、通讯作者信息、摘要和关键词。摘要写成一个不带小标题的段落，约 200 个英文词以内。关键词 3–10 个。Highlights 可选，MSC 按适用性填写。 |
| 正文 | 骨架按 Introduction、Related Work、Materials and Methods、Results、Discussion、Conclusions 组织。图和表按首次提及的顺序编号并配题注，期刊建议位图分辨率达到 600 dpi。方法和实验需要提供足够的细节以便复现。 |
| 引文 | *Mathematics* 使用 ACS 顺序数字式，包含图表题注中的引用。方括号引文在标点之前，用 `\cite{key}`，以 `\bibliography{references}` 载入 BibTeX 文件。类文件自动选取文献样式。完整保留文章标题，有 DOI 时建议提供。 |
| 末尾声明 | 按实际情况填写 Author Contributions、Funding、Data Availability Statement 和 Conflicts of Interest，再根据研究情况填写伦理审批、知情同意、补充材料及致谢。数据可用性声明对 Research Article 为必填。 |
| 投稿材料 | 将完整 LaTeX 源文件、参考文献、依赖及图像放入一个可重新编译的 ZIP。所有投稿文件总量上限为 120 MB。另附投稿信，说明贡献和期刊匹配度，并确认稿件未一稿多投以及所有作者均同意投稿。 |

如在研究设计、数据分析、解释或稿件内容生成中使用生成式 AI，按期刊要求在方法和致谢中披露实际用途。若新稿属于已发表会议文章的实质扩展，按指南在首页引用并说明原文，在投稿信中写明扩展内容。 [期刊政策](https://www.mdpi.com/journal/mathematics/instructions)

[期刊排版、引文与提交清单](https://www.mdpi.com/journal/mathematics/instructions)

```latex
\documentclass[mathematics,article,submit,moreauthors]{Definitions/mdpi}
```

## 准备并编译

在本目录运行。第一次用脚本下载并核验版本，获取未改动的官方 `Definitions/` 和 `official-example.tex`。如已下载同版 ZIP，可以使用 `python prepare_template.py --archive <ZIP路径>`。官方包、MDPI 标识及编译生成的 PDF 在本地使用。期刊限定官方模板用于投稿同行评议，公开仓库仅保存原创骨架、下载脚本和格式说明。 [期刊模板使用说明](https://www.mdpi.com/journal/mathematics/instructions) · [官方在线模板](https://www.overleaf.com/latex/templates/mdpi-article-template/fcpwsspfzsph)

```powershell
python prepare_template.py
latexmk -pdf -halt-on-error -interaction=nonstopmode main.tex
```

使用 Overleaf 时，可在官方模板项目中放入 `main.tex` 和 `references.bib`，选择 `main.tex` 作为主文件，编译器选 pdfLaTeX。图像按稿件引用的路径上传。 [MDPI 的本地与在线编译说明](https://www.mdpi.com/authors/latex)

### 投稿 ZIP 的目录示例

```text
main.tex
references.bib
Definitions/    # 本地取得的官方类和样式文件
figures/        # 稿件引用的图片，按实际文件路径放置
```

若正文拆成多个 `.tex` 文件，将被 `\input` 或 `\include` 引入的文件也放入 ZIP。提交前用这个 ZIP 在新目录里重新编译一次，确认引用、图表和作者信息都正常。

## 两阶段盲查方法与成本分析草稿（2026-12-22）

[三页独立预览](../../risk_uav/cost_v2/results/audit_draft.pdf) · [英文方法](audit_methods.tex) · [英文结果](audit_results.tex) · [敏感性分析](audit_sensitivity.tex) · [首轮结果](../../risk_uav/cost_v2/AUDIT_OBSERVED.md)

在本目录连续运行两次 `pdflatex audit_draft.tex` 可生成独立预览。正式合稿时，在 Materials and Methods 中使用 `\input{audit_methods}`，在 Results 中依次使用 `\input{audit_results}` 和 `\input{audit_sensitivity}`。已用官方 ACS 类在临时工程中完成三处插入的编译检查，保留 main.tex 作为写作骨架。第 2 页给出实际首轮盲查结果，第 3 页给出设计推算。完整对照工时和外部验证尚未完成，本文仍是局部草稿。
