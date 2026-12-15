"""Local HTML representations for the synthetic execution service."""
import json
import secrets
from datetime import datetime, timezone
from html import escape
from string import Template


def text(value):
    return escape(str(value), quote=True)


def link(url, title):
    return f'<a href="{text(url)}">{text(title)}</a>'


def records(value, base):
    if isinstance(value, list):
        return '<ol>'+''.join('<li>'+records(row,base)+'</li>' for row in value)+'</ol>'
    if not isinstance(value, dict):
        return text(value) if value is not None else '—'
    rows=[]
    for name,item in value.items():
        if name in ('issued','expires','created','finished','at','deadline') and isinstance(item,int):
            at=datetime.fromtimestamp(item,timezone.utc)
            content=f'<time datetime="{at.isoformat()}">{at:%Y-%m-%d %H:%M UTC}</time>'
        elif name=='content' and isinstance(item,str):
            artifact=json.loads(item)
            content=records(artifact,base) if artifact.get('format')=='research-observations-v1' else text(item)
        else:
            content=records(item,base)
        rows.append('<dt>'+text(name)+'</dt><dd>'+content+'</dd>')
    if 'source_id' in value and 'revision' in value:
        rows.append('<dt>↗</dt><dd>'+link(f"{base}/sources/{value['source_id']}/revisions/{value['revision']}",value['source_id'])+'</dd>')
    return '<dl>'+''.join(rows)+'</dl>'


def form(url,title,fields,confirm=''):
    hidden={**fields,'key':fields.get('key') or secrets.token_hex(16)}
    controls=''.join(f'<input type="hidden" name="{text(k)}" value="{text(v)}">' for k,v in hidden.items() if k != 'confirm')
    if confirm:
        controls+=f'<label><input type="checkbox" name="confirm" value="authorize" required>{text(confirm)}</label>'
    return f'<form method="post" action="{text(url)}">{controls}<button>{text(title)}</button></form>'


def page(handler, route, brands, result, fields=None, status=200):
    from server import UI
    brand, brief, revision, operation, kind, identifier, action=route.groups()
    base=f'/brands/{brand}/research'
    path=handler.path.partition('?')[0]
    en=handler.server.lang=='en'
    def tr(en_text,ar_text):
        return en_text if en else ar_text
    authorize=tr('Authorize research','تفويض البحث')
    confirm=tr('I authorize this synthetic research plan','أفوّض تنفيذ خطة البحث التجريبية هذه')
    controls=''
    if status!=200:
        view='research_execution_error'
        title=tr('Research request','طلب البحث')
        messages={'stale_preview':tr('Reload the plan before authorizing.','حدّث الخطة قبل التفويض.'),
                  'confirmation_required':tr('Confirm authorization.','أكّد التفويض.'),
                  'invalid_budget':tr('Enter a budget from 1 to 10000.','أدخل ميزانية من 1 إلى 10000.')}
        body='<p role="alert">'+text(messages.get(result['error'],tr('Request could not be completed.','تعذر إتمام الطلب.')))+'</p>'
        if operation=='grants':
            budget=(fields or {}).get('budget','')
            query='?budget='+budget if budget.isascii() and budget.isdigit() and len(budget)<=5 else ''
            controls+=link(path.rsplit('/',1)[0]+'/execution-plan'+query,tr('Reload plan','تحديث الخطة'))
        if fields and (status==503 or result['error'] in ('confirmation_required',)):
            controls+=form(path,authorize if operation else tr('Retry','إعادة المحاولة'),fields,confirm if operation else '')
    else:
        body=records(result,base)
        if operation:
            view='research_execution_plan'
            title=tr('Research execution plan','خطة تنفيذ البحث')
            body='<p>'+tr('Research authorization uses the execution-plan digest. Discovery preview has its own digest.','يستخدم التفويض بصمة خطة التنفيذ. لمعاينة الاكتشاف بصمة مستقلة.')+'</p>'+body
            budget=result['plan']['limits']['max_tokens']
            controls=(f'<form method="get" action="{text(path)}"><label>'+tr('Preview token budget','ميزانية الرموز للمعاينة')+
                      f' <input type="number" min="1" max="10000" required name="budget" value="{budget}"></label>'
                      +'<button>'+tr('Update preview','تحديث المعاينة')+'</button></form>')
            controls+=form(path.rsplit('/',1)[0]+'/grants',authorize,dict(digest=result['digest'],budget=result['plan']['limits']['max_tokens']),confirm)
            controls+=link(f'{base}/briefs/{brief}/grants',tr('Grant history','سجل التفويضات'))
        elif brief:
            view='research_grant_history'
            title=tr('Grant history','سجل التفويضات')
            for row in result['items']:
                controls+=link(f"{base}/grants/{row['grant_id']}",tr('Research grant','تفويض البحث')+' #'+str(row['grant_id']))
            if result['next_before']:
                controls+=link(path+'?before='+str(result['next_before']),tr('Next','التالي'))
        elif kind=='grants':
            view='research_grant_receipt'
            title=tr('Research grant','تفويض البحث')
            brief_url=f"{base}/briefs/{result['brief_id']}"
            controls+=link(brief_url+'/grants',tr('Grant history','سجل التفويضات'))
            controls+=link(brief_url+f"/revisions/{result['revision']}/execution-plan",tr('Review execution plan','عرض خطة التنفيذ'))
            if result['state']=='active':
                controls+=form(path+'/runs',tr('Start run','بدء التشغيل'),{})
            if result['run']:
                controls+=link(f"{base}/runs/{result['run']['id']}",tr('Inspect run','عرض التشغيل'))
            if result['state'] in ('used','active'):
                controls+=form(path+'/revoke',tr('Revoke grant','سحب التفويض'),{})
        else:
            view='research_run'
            title=tr('Research run','تشغيل البحث')
            controls+=link(f"{base}/grants/{result['run']['grant_id']}",tr('Grant receipt','إيصال التفويض'))
            controls+=link(handler.path,tr('Refresh status','تحديث الحالة'))
            if result['run']['status']=='running':
                controls+=form(path+'/cancel',tr('Cancel run','إلغاء التشغيل'),{})
            if result['events']:
                controls+=link(path+'?cursor='+str(result['next_cursor']),tr('More events','المزيد من الأحداث'))
    template=UI/(view+'.html')
    source=template.read_text(encoding='utf-8') if template.exists() else '<section>$content</section>$commands'
    return handler.page(title,Template(source).substitute(content=body,commands=controls),status,handler.brand_nav(brand,brands))
