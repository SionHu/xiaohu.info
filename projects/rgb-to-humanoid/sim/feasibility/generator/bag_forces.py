from p123 import *
import csv
with (out/'support.csv').open('w') as file:
 w=csv.writer(file,lineterminator='\n')
 w.writerow(['hand','ms','hand_vertical_N','gravity_N','clearance_mm','center_height_mm'])
 for handname in cfg['hands']:
  t=[]
  result,_=test(handname,make(handname),mu=.65,offset=0,z0=.255,trace=t)
  for k,f,z,h in t:w.writerow([handname,k,round(f,3),round(mass*9.81,3),round(z*1000,3),round(h*1000,3)])
  print(handname,max(row[1] for row in t if row[0]>=850),mass*9.81,flush=True)
