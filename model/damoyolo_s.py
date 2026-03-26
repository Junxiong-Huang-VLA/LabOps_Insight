#!/usr/bin/env python3
#-*- coding:utf-8 -*-
# Copyright (C) Alibaba Group Holding Limited. All rights reserved.

import pprint
import sys
import os
import importlib

from abc import ABCMeta
from tabulate import tabulate
from easydict import EasyDict as easydict
from os.path import join, dirname

def get_config_by_file(config_file):
    try:
        sys.path.append(os.path.dirname(config_file))
        current_config = importlib.import_module(os.path.basename(config_file).split(".")[0])
        exp = current_config.Config()
    except Exception:
        raise ImportError("{} doesn't contains class named 'Config'".format(config_file))
    return exp


def parse_config(config_file):
    """
    get config object by file.
    Args:
        config_file (str): file path of config.
    """
    assert (
        config_file is not None
    ), "plz provide config file"
    if config_file is not None:
        return get_config_by_file(config_file)


TinyNAS = {
    "name": "TinyNAS",
    "structure_file": "tinynas_s.txt",
    "out_indices": (2, 4, 5),
    "out_channels": (128, 256, 512),
    "with_spp": True,
    "use_focus": True,
    "act": "relu",
    "need_conv1": False,
    "reparam": True
    }


GiraffeNeckV2 = {"name": "GiraffeNeckV2",
            "depth": 1.0,
            "width": 0.5,
            "in_channels": [256, 512, 1024],
            "out_channels": [192, 384, 768],
            "depthwise": False,
            "act": "relu",
            "spp": False,
            "reparam_mode": True,
            "block_name": 'BasicBlock_3x3_Reverse',
        }


GFocalV2 = { "name" : "GFocalV2",
           "num_classes": 80,
           "nms": True,
           "use_ese": False,
           "in_channels": [96, 192, 384],
           "stacked_convs": 0,
           "reg_channels": 64,
           "feat_channels": [96, 192, 384],
           "reg_max": 16,
           "add_mean": True,
           "norm": "bn",
           "act": "silu",
           "start_kernel_size": 3,
           "conv_groups": 2,
           "conv_type": "BaseConv",
           "nms_conf_thre": 0.6,
           "nms_iou_thre": 0.7,
           "simlqe":True,
           "use_lqe": False,
         }


model = easydict({
         "backbone": TinyNAS,
         "neck": GiraffeNeckV2,
         "head": GFocalV2,
         "name": "damoyolo_s.pt",
         "class_map": "coco_label_map.pkl",
         })


testing = easydict({
            "use_tta": False,
            "augmentation": None,
            "conf_threshold": 0.05,
            "nms_iou_threshold": 0.7,
            "multi_gpu": True,
            "input_min_size": (640,),
            "input_max_size": 640,
            "images_per_batch": 64,
          })

dataset = easydict({
         "data_dir": None,
         "data_list": {},
         "class2id": {},
         "num_workers": 4,
         "data_test": (),
         "aspect_ratio_grouping": False,
         "multiscale_range": 5,
         "size_divisibility": 32,
         "input_pixel_mean": [0.0, 0.0, 0.0],
         "input_pixel_std": [1.0, 1.0, 1.0],
         "input_to_bgr255": False,
         })

class Config(metaclass=ABCMeta):
    def __init__(self):
        super().__init__()
        self.model = model
        self.testing = testing
        self.dataset = dataset

    def __repr__(self):
        table_header = ["keys", "values"]
        exp_table = [
            (str(k), pprint.pformat(v, compact=True))
            for k, v in vars(self).items()
            if not k.startswith("_")
        ]
        return tabulate(exp_table, headers=table_header, tablefmt="fancy_grid")



