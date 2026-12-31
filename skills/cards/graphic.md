## THẺ `graphic`
Tối đa 6 node, 3 layer, nhãn node ≤ 22 ký tự, nhãn cạnh ≤ 14. Mọi `from`/`to` phải trỏ tới id có thật.
{"layout":"graphic","title":"<luồng dữ liệu nói lên điều gì>","conclusion":"<điểm nghẽn hoặc quyết định>","graphic_spec":{"kind":"ai_architecture","layers":[{"id":"a","label":"<tầng>"}],"nodes":[{"id":"n1","layer":"a","label":"<khối>","sub":"<thông số>"}],"edges":[{"from":"n1","to":"n2","flow":"data"}]},"source":"<tệp>"}
Chỉ vẽ khối có trong nguồn. Không thêm "PLC", "Cloud" nếu nguồn không nhắc.
