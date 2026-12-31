"""Huấn luyện và đánh giá trên bộ dữ liệu thống nhất."""
from pathlib import Path
import argparse,json
from rr_ml.training60 import run

def main():
    p=argparse.ArgumentParser();p.add_argument('--rebuild-cache',action='store_true');a=p.parse_args();root=Path(__file__).resolve().parent
    run(root,json.loads((root/'config.json').read_text(encoding='utf-8')),force=a.rebuild_cache)
    print('DA XUAT models/RR60_Export/rr_model.h. Firmware dang trien khai khong bi thay doi.')

if __name__=='__main__':main()
