# happiness lab · مساحة التسويق
شغّل من جذر المشروع باستخدام Python 3.12 وأمر `python3 server.py`. افتح المسار / على المنفذ المحلي 3000. تُنشأ قاعدة SQLite تلقائيًا في .local/marketing.sqlite3. يمكن تحديد قاعدة أو منفذ آخر بالخيارين --db و--port. اختر البراند لإنشاء مسودة حملة وعرض مقترحاته. شغّل اختبار التكامل بأمر `python3 -m unittest -v`.

تفاصيل العقد والتسليم في docs/FRONTEND_CONTRACTS.md. هذه نسخة تأسيس مستقلة أُعدّت عندما كان المستودع البعيد فارغًا.

## Local development
Use Python 3.12. Run `python3 -m unittest -v`, then `python3 server.py` and visit the root on local port 3000. Run `python3 server.py --tenant sample --port 3001` for an independent synthetic tenant. Stop either process with Ctrl-C. Each fixture has its own database under .local/. Use synthetic drafts only. Start with docs/PROJECT_STATUS.md and docs/FRONTEND_CONTRACTS.md.
