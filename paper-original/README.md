# ICSI 2026 小论文归档

*A General Framework for Semi-Automatic Annotation Based on 3D-2D Geometry-Semantic Consistency for Embodied AI*

- [文稿目录](manuscript/) 包含 Word、原论文 PDF、Camera-ready PDF 以及最终 [LaTeX 源稿](manuscript/latex/samplepaper.tex) 和五张配套图。
- [汇报资料](presentation/) 包含完整 PPT、讲稿和逐页解读。[作者修改思路](notes/) 与 [单独的图稿](figures/) 一并归档。
- [CenterPoint 推理脚本](code/demo_inference.py) 是本地小论文代码中独立于上游的部分，生成论文中的三维几何候选。

脚本使用 [MMDetection3D 1.4.0 对应的上游提交](https://github.com/open-mmlab/mmdetection3d/tree/fe25f7a51d36e3702f961e198894580d83c4387b)。从该版本的根目录运行脚本前，将 `checkpoint_file` 和 `pcd_file` 设为本地的权重及点云路径。源脚本只运行 CenterPoint 三维候选生成，完整的几何与语义验证步骤见论文。 [上游 CenterPoint 配置与权重](https://github.com/open-mmlab/mmdetection3d/tree/fe25f7a51d36e3702f961e198894580d83c4387b/configs/centerpoint)

LaTeX 源稿可在 `manuscript/latex` 中以 `samplepaper.tex` 为入口编译，引用条目写在正文结尾。
