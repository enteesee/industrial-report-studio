## THẺ `kpi`
Bắt buộc: 2–4 `kpis`, mỗi thẻ `label` (≤ 24), `value` (chỉ số), `unit` tách riêng. `target`, `delta` chỉ ghi khi nguồn có.
{"layout":"kpi","title":"<kết luận>","conclusion":"<hệ quả>","kpis":[{"label":"<chỉ số>","value":"<số>","unit":"<đơn vị>","target":"<ngưỡng>","rag":"green|amber|red"}],"source":"<tệp>"}
Không có ngưỡng → bỏ `target`, đặt `rag` = "amber". Không bịa `sparkline`.
