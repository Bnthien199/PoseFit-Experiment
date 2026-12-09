from pathlib import Path
import sys,os
sys.dont_write_bytecode=True;sys.path.insert(0,str(Path(__file__).resolve().parent/'code'))
from common30 import *
def main():
 import argparse
 p=argparse.ArgumentParser(description='Isolated H30 Qt Automatic H24 candidate;not promoted,not exercise-accuracy accepted');p.add_argument('--preflight-only',action='store_true');p.add_argument('--recording');p.add_argument('--camera',type=int,default=0);p.add_argument('--backend',choices=['DSHOW','MSMF'],default='DSHOW');p.add_argument('--webcam',action='store_true');a=p.parse_args()
 if not 0<=a.camera<=63:p.error('Camera index must be0..63')
 loaded,bundle=models()
 if a.preflight_only:print(json.dumps(dict(PASS=True,runtime='H24Automatic',candidate='H30Qt',production_modified=False,camera_opened=False,diagnostics=loaded.diagnostics),default=str));return 0
 from PySide6 import QtWidgets,QtGui
 from gui30 import Window
 app=QtWidgets.QApplication([]);app.setFont(QtGui.QFont('Segoe UI',10));w=Window(loaded,bundle);w.backend.setCurrentText(a.backend);w.index.setValue(a.camera)
 if a.recording:
  i=w.sources.findData(a.recording)
  if i<0:raise ValueError('Choose one of the four pinned demo recording IDs')
  w.sources.setCurrentIndex(i)
 elif a.webcam:w.sources.setCurrentIndex(0)
 w.show();return app.exec()
if __name__=='__main__':raise SystemExit(main())
