import hashlib, os
loc = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"
fs = [("frame300","f3fr_p0007_c0_37_1920x1080.raw"),
      ("frame301","f3fr_p0013_c0_37_1920x1080.raw"),
      ("frame302","f3fr_p0019_c0_37_1920x1080.raw")]
bufs={}
for name,f in fs:
    b=open(os.path.join(loc,f),'rb').read()
    bufs[name]=b
    print("%s  %d B  sha256=%s" % (name, len(b), hashlib.sha256(b).hexdigest()[:32]))
print()
a,b,c = bufs["frame300"], bufs["frame301"], bufs["frame302"]
def cmp(x,y,n1,n2):
    diff = sum(1 for i in range(0,len(x),1) if x[i]!=y[i])
    print("%s vs %s : differing bytes = %d / %d (%.4f%%)" % (n1,n2,diff,len(x),100.0*diff/len(x)))
cmp(a,c,"frame300","frame302")
cmp(a,b,"frame300","frame301")