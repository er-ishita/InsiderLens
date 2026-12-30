"""One end-of-day snapshot per active user per day."""
import random, csv
from pathlib import Path
from datetime import date,timedelta
DATA=Path(__file__).resolve().parents[1]/'data'/'history.csv'
def generate():
    rng=random.Random(42)
    teams=['Engineering','Finance','Operations','HR','IT Administration']
    with DATA.open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('date user_id department device_id login_hour files_accessed download_mb sensitive_files failed_logins'.split())
        for i in range(1,101):
            files,mb,start=(10,50,9) if i==42 else (rng.randint(8,60),rng.randint(25,400),rng.randint(7,11))
            for day in range(30):
                count=max(1,round(rng.gauss(files,files*.25)))
                writer.writerow([date(2026,11,29)+timedelta(days=day),f'EMP_{i:03}',teams[(i-1)%5],
                    f'DEV_{i:03}',round(rng.gauss(start,.8)),count,round(mb*rng.lognormvariate(0,.4),2),
                    rng.randint(0,count//3),rng.choice([0]*9+[1,2])])
if __name__=='__main__':
    generate()
