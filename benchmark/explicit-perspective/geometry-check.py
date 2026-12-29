"""Independent eight-equation homography oracle; no product/runtime change."""
import numpy as np,cv2,json
from pathlib import Path
P=Path(__file__).resolve().parent
def dlt(src,dst):
 A=[];b=[]
 for (x,y),(u,v) in zip(src,dst):
  A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
  b.extend([u,v])
 return np.r_[np.linalg.solve(A,b),1].reshape(3,3)
def project(a,H):
 z=np.c_[np.asarray(a),np.ones(len(a))]@H.T
 return z[:,:2]/z[:,2,None]
r=np.random.default_rng(41159);out=[]
for j in range(250):
 width,height=map(int,r.integers(50,1600,size=2));source=np.array([[0,0],[width-1,0],[width-1,height-1],[0,height-1]],dtype=float)
 a,b=map(int,r.integers(20,2200,size=2));quad=np.array([[0,0],[a,0],[a,b],[0,b]],dtype=float)+r.uniform(-.08,.08,(4,2))*[a,b]+[a/6,b/6]
 # Float32 corner convention matches OpenCV input; independently solve with same frozen quantized corner coordinates.
 src=source.astype(np.float32).astype(float);dst=quad.astype(np.float32).astype(float)
 A=dlt(src,dst);B=cv2.getPerspectiveTransform(src.astype(np.float32),dst.astype(np.float32))
 points=r.uniform([-.5,-.5],[width-.5,height-.5],size=(32,2));pa=project(points,A);pb=project(points,B)
 error=float(np.max(abs(pa-pb)));assert error<1e-3,(j,error)
 rt=project(pa,np.linalg.inv(A));err=float(np.max(abs(points-rt)));assert err<1e-8,(j,err)
 out.append({'id':j,'max_cv_oracle_pixel_error':error,'max_roundtrip_pixel_error':err})
(P/'geometry-oracle.json').write_text(json.dumps(out,indent=2)+'\n')
print(len(out),'max cv/oracle',max(x['max_cv_oracle_pixel_error'] for x in out),'max roundtrip',max(x['max_roundtrip_pixel_error'] for x in out))

# Negative established by a known nonlinear map, not OCR: outer corners are
# identical to a flat rectangle, interior points are displaced. A four-corner
# homography cannot distinguish the two or establish planarity.
flat=np.asarray([[0,0],[999,0],[999,1399],[0,1399]],dtype=float)
H=dlt(flat,flat)
interior=np.array([[x,y] for y in np.linspace(0,1399,21) for x in np.linspace(0,999,21)])
nonplanar=interior.copy();nonplanar[:,1]+=35*np.sin(np.pi*interior[:,0]/999)*np.sin(np.pi*interior[:,1]/1399)
error=np.linalg.norm(project(nonplanar,H)-interior,axis=1)
negative={'synthetic_nonprojective_geometry_only':True,'same_outer_corners':flat.tolist(),'sample_points':len(interior),'known_center_shift_px':float(error.max()),'four_corner_inverse_does_not_restore_interior':True}
(P/'nonplanar-control.json').write_text(json.dumps(negative,indent=2)+'\n')
print(negative)
