from ml import analyze_activity, get_profile
import json
from pathlib import Path

normal=dict(user_id='EMP_042',department='Finance',timestamp='2026-12-29T10:30:00+05:30',
    activity_type='file_access',device_id='DEV_042',login_hour=9,files_accessed=10,
    download_mb=50,sensitive_files=2,failed_logins=0,new_device=False,off_hours=False,
    permission_violation=False,usb_connected=False,approved_activity=False)
night=dict(normal,timestamp='2026-12-29T00:30:00+05:30',login_hour=0,device_id='DEV_098',
    off_hours=True,new_device=True,activity_type='login',files_accessed=0,download_mb=0,sensitive_files=0)
volume=dict(activity_type='file_download',files_accessed=500,download_mb=4800,sensitive_files=350)
cases={'Normal':normal,'Midnight':night,'Failed logins':dict(night,failed_logins=4),
       'Bulk download':dict(night,**volume,failed_logins=3,permission_violation=True),
       'Approved backup':dict(normal,**volume,approved_activity=True)}
for i,event in enumerate(cases.values(),1):
    event['event_id']=f'EVT_{i:04}'

if __name__=='__main__':
    print('EMP_042 historical profile',get_profile('EMP_042'))
    examples=[]
    for name,event in cases.items():
        result=analyze_activity(event)
        print(name,result['risk_score'],result['risk_level'],result['threat_type'])
        print('  '+' | '.join(result['risk_factors']))
        examples.append(dict(scenario=name,input=event,output=result))
    Path(__file__).with_name('contracts').joinpath('examples.json').write_text(json.dumps(examples,indent=2))
