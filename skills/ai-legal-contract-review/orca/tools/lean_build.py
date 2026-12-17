"""Compile the dependency graph and build portable, private case proofs."""
from pathlib import Path
import tempfile,os,subprocess
ROOT=Path(__file__).resolve().parents[1]
MODULES=('Decision','LegalRelation','Applicability','Claim','Completeness',
         'Permission','NormConflict','Counterexample','Obligation','MinimalEdit',
         'TaskCompleteness','EvidenceDependency','RevisionImpact','DecisionReadiness')

def source():
    chunks=['import Init']
    for name in MODULES:
        text=(ROOT/'verification'/(name+'.lean')).read_text(encoding='utf-8')
        chunks.append('\n'.join(line for line in text.splitlines() if not line.startswith('import ')))
    return '\n\n'.join(chunks)+'\n'

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        for name in MODULES:
            subprocess.run(['lean','-o',str(Path(tmp)/(name+'.olean')),name+'.lean'],
                cwd=ROOT/'verification',env={**os.environ,'LEAN_PATH':tmp},check=True)
            print('Checked',name,flush=True)
        path=Path(tmp)/'Bundle.lean'
        path.write_text(source(),encoding='utf-8')
        subprocess.run(['lean',str(path)],cwd=ROOT,check=True)
