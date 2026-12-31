"""Báo cáo duy nhất từ bộ dữ liệu và kết quả kiểm tra hiện hành."""
import json,html
import pandas as pd
from rr_report import metrics,write_json
from research_support import error_frame,cluster_interval

def write_complete_report(ctx):
    root=ctx['root'];out=root/'reports';pred=error_frame(ctx)
    har4=json.loads((root/'outputs/har4/evaluation.json').read_text())
    summary={'title':'Hệ thống ước lượng nhịp thở tại biên','dataset':'THONG_NHAT',
      'raw_records':len(ctx['audit']),'training_files':len(ctx['meta']),
      'evaluated_people':int(pred.person.nunique()),'rr_oof':metrics(pred.rrgt,pred.prediction_oof),
      'mape_pct':float(pred.absolute_relative_error_pct.mean()),
      'median_train_baseline':metrics(pred.rrgt,pred.median_oof),
      'within_2_bpm_pct':float(100*(pred.absolute_error_bpm<=2).mean()),
      'model_id':ctx['evaluation']['model_id'],'final_candidate':ctx['evaluation']['final_candidate'],
      'har_readiness':ctx['har_readiness'],'har4_offline_evaluation':har4,'signal_example':ctx['signal']['path'],
      'example_selection_rule':ctx['signal']['selection_rule'],
      'deployed_model_unchanged':True,'physical_board_tested_now':False}
    summary['embedded_rx_export']=json.loads((root/'models/HAR4_Export/export.json').read_text()) if (root/'models/HAR4_Export/export.json').exists() else None
    summary['new_firmware_builds_available']=(root/'reports/arduino_build_rx_ml501.json').exists()
    rows=[]
    for name,g in [('TOAN_BO',pred)]+list(pred.groupby('hanh_dong',sort=True)):
      rows.append({'group':name,**metrics(g.rrgt,g.prediction_oof),
        'mape_pct':g.absolute_relative_error_pct.mean(),'within_2_bpm_pct':100*(g.absolute_error_bpm<=2).mean()})
    table=pd.DataFrame(rows)
    table.to_csv(out/'tables_chi_tiet/chi_so_RR_thong_nhat.csv',index=False,encoding='utf-8-sig')
    cluster_interval(pred).to_csv(out/'tables_chi_tiet/do_bat_dinh_theo_nguoi.csv',index=False,encoding='utf-8-sig')
    pred.to_csv(out/'tables_chi_tiet/sai_so_tung_ban_ghi.csv',index=False,encoding='utf-8-sig')
    write_json(out/'summary_complete.json',summary);m=summary['rr_oof']
    paragraphs=[
      f"Một bộ dữ liệu thống nhất gồm {len(ctx['audit'])} bản ghi sau loại bản sao; {len(ctx['meta'])} bản ghi đạt điều kiện RR60. Nested leave-one-person-out trên {len(pred)} bản ghi của {pred.person.nunique()} người. Mỗi bản ghi đóng góp một cửa sổ đầu 60 giây; RRGT giữ nguyên.",
      f"MAE {m['mae_bpm']:.3f}; RMSE {m['rmse_bpm']:.3f}; bias {m['bias_bpm']:.3f} nhịp/phút; R² {m['r2']:.3f}; MAPE {summary['mape_pct']:.2f}%. Tỷ lệ trong ±2 nhịp/phút: {summary['within_2_bpm_pct']:.1f}%. Đây là mức khảo sát kỹ thuật, không phải tiêu chuẩn nghiệm thu y tế.",
      f"Mô hình final: {ctx['evaluation']['final_candidate']['name']}, ID {summary['model_id']}. Xuất trong models/RR60_Export và đã nhúng vào hai sketch RX có hậu tố ML501. Các sketch RX cũ giữ mô hình đang triển khai; board chỉ cập nhật sau khi nạp bản mới.",
      "Tín hiệu minh họa chọn theo chất lượng đầu vào và độ đều chu kỳ, không theo RRGT hoặc sai số. Bảng đánh giá giữ đầy đủ lỗi. Pha tăng/giảm CSI là hướng biến thiên biên độ; chưa có mốc tham chiếu hít vào/thở ra. Pha phổ là pha Fourier của chuỗi biên độ, không phải pha IQ.",
      f"HAR4 được huấn luyện lại bằng đúng ACC gốc từ {har4['training_files']} file trong tập RR60, gồm {har4['windows']} cửa sổ 50 mẫu. Kiểm tra tách theo {har4['people']} người: accuracy {100*har4['accuracy']:.2f}%, balanced accuracy {100*har4['balanced_accuracy']:.2f}%. Mô hình đã xuất C++ cho hai RX ML501. Nhánh ngã/chạy cũ được giữ riêng và không nằm trong đánh giá HAR4. Các sketch RX cũ không thay đổi. Kết quả OOF không phải phép đo trên phần cứng thực tế."]
    (out/'BAO_CAO_CHI_TIET.md').write_text('# Hệ thống ước lượng nhịp thở tại biên\n\n'+'\n\n'.join(paragraphs),encoding='utf-8')
    cards=''.join('<article><h2>'+html.escape(x['title'])+'</h2><a href="'+x['png'].replace('.png','.svg')+'"><img loading="lazy" src="'+x['png']+'" alt="'+html.escape(x['title'])+'"></a><p>'+html.escape(x['caption'])+'</p></article>' for x in ctx['gallery'])
    page='<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hệ thống ước lượng nhịp thở tại biên</title><style>body{font:16px/1.65 system-ui,sans-serif;color:#20384b;background:#f3f6f8;margin:0}main{max-width:1380px;margin:auto;padding:45px 30px}h1{font-size:36px}h2{font-size:23px}header,article{background:white;padding:32px;margin-bottom:24px;border-radius:14px;border:1px solid #dce5eb}img{width:100%;height:auto}p{color:#475d6e}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:10px;text-align:right;border-bottom:1px solid #dce5eb}th:first-child,td:first-child{text-align:left}a{color:#167da7}</style><main><header><h1>Hệ thống ước lượng nhịp thở tại biên</h1>'
    page+=''.join('<p>'+html.escape(p)+'</p>' for p in paragraphs)+table.round(3).to_html(index=False,border=0)+'</header>'+cards+'</main></html>'
    (out/'BAO_CAO_CHI_TIET.html').write_text(page,encoding='utf-8');return summary
