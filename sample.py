from predict import *
rng=np.random.default_rng(18)
for folder,years in [('demo/history',[2021,2022,2023]),('demo/current',[2024])]:
    rows=[]
    for year in years:
        for i in range(21):
            level=rng.normal(65,10)
            for sem in range(1,8 if year==2024 else 9):
                for j,s in enumerate(subjects if sem==8 else ['Course '+str(k) for k in range(1,6)]):
                    mark=level+sem-j+rng.normal(0,4)
                    rows.append([year,f'S{i+1:03}',sem,s,round(np.clip(mark/2,0,50)),50,round(np.clip(mark+rng.normal(2,4),0,100)),100])
    df=pd.DataFrame(rows,columns=cols)
    df.to_csv(ROOT/(folder+'.csv'),index=False)
    if not (ROOT/(folder.replace("demo","real")+".csv")).exists():df.head(0).to_csv(ROOT/(folder.replace('demo','real')+'.csv'),index=False)
