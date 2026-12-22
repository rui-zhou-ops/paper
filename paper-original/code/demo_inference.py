from mmdet3d.apis import init_model, inference_detector
import numpy as np

# 1. 指定配置文件和权重文件的路径
config_file = 'configs/centerpoint/centerpoint_voxel01_second_secfpn_head-circlenms_8xb4-cyclic-20e_nus-3d.py'
checkpoint_file = 'checkpoints/centerpoint_01voxel_nuscenes.pth'

# 2. 指定一张 nuScenes 测试点云的路径 (请确保路径下有这个文件)
# 注意：你需要将路径替换为你本地 mini 数据集里的实际 .bin 文件路径
# 请将下面最后那个长长的一串 .bin 文件名，替换为你 LIDAR_TOP 文件夹里真实存在的一个文件名！
pcd_file = 'D:/mm3d/mmdetection3d/data/nuscenes/samples/LIDAR_TOP/n008-2018-08-01-15-16-36-0400__LIDAR_TOP__1533151603547590.pcd.bin'
# 3. 初始化 3D 几何提议生成器 (加载到 GPU)
print("正在加载 CenterPoint 模型...")
model = init_model(config_file, checkpoint_file, device='cuda:0')

# 4. 执行推理，生成 3D 提议集合
print(f"正在对点云 {pcd_file} 进行推理...")
result, data = inference_detector(model, pcd_file)

# 5. 提取论文中定义的 B_3D 集合参数
pred_instances = result.pred_instances_3d
bboxes_3d = pred_instances.bboxes_3d.tensor.cpu().numpy() # 包含 (xc, yc, zc, l, w, h, yaw)
scores = pred_instances.scores_3d.cpu().numpy()            # 包含置信度得分 s
labels = pred_instances.labels_3d.cpu().numpy()            # 包含类别 c

print(f"推理完成！共生成了 {len(bboxes_3d)} 个 3D 几何提议。")

# （可选）你可以根据论文 3.3 节的阈值进行过滤
tau_3d = 0.3 
valid_indices = scores >= tau_3d
filtered_bboxes = bboxes_3d[valid_indices]
filtered_scores = scores[valid_indices]

print(f"经过阈值 {tau_3d} 过滤后，保留了 {len(filtered_bboxes)} 个高置信度提议。")