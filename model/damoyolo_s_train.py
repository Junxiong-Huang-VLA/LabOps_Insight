# Copyright (C) Alibaba Group Holding Limited. All rights reserved.

# Model
TinyNAS = {
            'name': 'TinyNAS_res',
            'structure_file': 'tinynas_L25_k1kx.txt',
            'out_indices': (2, 4, 5),
            'with_spp': True,
            'use_focus': True,
            'act': 'relu',
            'reparam': True,
        }
GiraffeNeckV2 = {
            'name': 'GiraffeNeckV2',
            'depth': 1.0,
            'hidden_ratio': 0.75,
            'in_channels': [128, 256, 512],
            'out_channels': [128, 256, 512],
            'act': 'relu',
            'spp': False,
            'block_name': 'BasicBlock_3x3_Reverse',
        }
ZeroHead = {
            'name': 'ZeroHead',
            'num_classes': 80,
            'in_channels': [128, 256, 512],
            'stacked_convs': 0,
            'reg_max': 16,
            'act': 'silu',
            'nms_conf_thre': 0.05,
            'nms_iou_thre': 0.7
        }
model = {
         "backbone": TinyNAS,
         "neck": GiraffeNeckV2,
         "head": ZeroHead,
         "name": "damoyolo_s.pt",
         "class_map": "coco_label_map.pkl",
         }

# Augment
SADA = {
    'box_prob':
    0.3,
    'num_subpolicies':
    5,
    'scale_splits': [2048, 10240, 51200],
    'autoaug_params':
    (6, 9, 5, 3, 3, 4, 2, 4, 4, 4, 5, 2, 4, 1, 4, 2, 6, 4, 2, 2, 2, 6, 2, 2, 2,
     0, 5, 1, 3, 0, 8, 5, 2, 8, 7, 5, 1, 3, 3, 3),
}
Mosaic_Mixup = {
    'mosaic_prob': 1.0,
    'mosaic_scale': (0.1, 2.0),
    'mosaic_size': (640, 640),
    'mixup_prob': 0.15,
    'mixup_scale': (0.5, 1.5),
    'degrees': 10.0,
    'translate': 0.2,
    'shear': 2.0
}
train_transform = {
    'image_mean': [0.0, 0.0, 0.0],
    'image_std': [1.0, 1.0, 1.0],
    'image_max_range': (640, 640),
    'flip_prob': 0.5,
    'autoaug_dict': SADA
}
test_transform = {
    'image_mean': [0.0, 0.0, 0.0],
    'image_std': [1.0, 1.0, 1.0],
    'image_max_range': (640, 640),
    'flip_prob': 0.0,
}
train_aug = {
    'mosaic_mixup': Mosaic_Mixup,
    'transform': train_transform,
}
test_aug = {
    'transform': test_transform,
}

# train & test
miscs = {
        "print_interval_iters": 50,
        "output_dir": "./workdirs",
        "exp_name": "damoyolo_s",
        "seed": 1234,
        "eval_interval_epochs": 1,
        "ckpt_interval_epochs": 1,
        "num_workers": 4,
        }

train = {
            "gpu_ids":[0,1,2,3,4,5,6,7],
            # ema
            "ema": True,
            "ema_momentum": 0.9998,
            # optimizer
            "warmup_start_lr": 0,
            "base_lr_per_img": 0.01/64,
            "momentum": 0.9,
            "weight_decay": 5e-4,
            # scheduler
            "min_lr_ratio": 0.05,
            "batch_size": 256,
            "total_epochs": 300,
            "warmup_epochs": 5,
            "no_aug_epochs": 16,
            "resume_path": None,
            "finetune_path": None,
            "augment": train_aug,
            }


test = {
        "augment": test_aug,
        "batch_size": 256,
        "checkpoint_path": None,
          }

dataset = {
         "train_image_dir": './datasets/coco/coco_2017/train2017',
         "val_image_dir": './datasets/coco/coco_2017/val2017',
         "train_ann": './datasets/coco/coco_2017/annotations/instances_train2017.json',
         "val_ann": './datasets/coco/coco_2017/annotations/instances_val2017.json',
         }

