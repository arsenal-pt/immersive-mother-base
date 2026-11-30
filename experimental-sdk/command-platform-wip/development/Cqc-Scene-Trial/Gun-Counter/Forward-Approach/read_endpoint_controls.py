"""Narrow endpoint reader for the already-qualified18-unit/56-slot private bodies.
First native keys only; final keys only for our own uniform one-frame R1 outputs.
This is not a general GANI importer or a pose solver.
"""
import ctypes
import math
import struct
import numpy as np

F = np.float32
crt = ctypes.CDLL("ucrtbase.dll")
crt.sinf.argtypes = [ctypes.c_float]
crt.sinf.restype = ctypes.c_float
crt.cosf.argtypes = [ctypes.c_float]
crt.cosf.restype = ctypes.c_float

def bits(data, start, count):
    if start < 0 or count < 0 or start+count > 8*len(data):
        raise ValueError("Packed bit bounds")
    size=(start%8+count+7)//8
    return (int.from_bytes(data[start//8:start//8+size],"little")>>(start%8))&((1<<count)-1)

def quat(data, start, width):
    if width != 12:
        raise ValueError("Only the actual verified12-bit quaternion input is supported")
    a,b,c=(bits(data,start+i*width,width) for i in range(3))
    signs=bits(data,start+3*width,3)
    inv=F(1)/F((1<<width)-1)
    ft,x,y=F(a)*inv,F(b)*inv,F(c)*inv
    theta=F(F(ft*F(3.14159274))*F(.5))
    z=F(F(1)-x)-y
    length=F(F(z*z+y*y)+x*x)
    inv_length=F(1)/F(np.sqrt(length))
    scale=F(crt.sinf(float(theta)))*inv_length
    value=np.array([F(F(x*F(-1 if signs&1 else 1))*scale),
        F(F(y*F(-1 if signs&2 else 1))*scale),
        F(F(z*F(-1 if signs&4 else 1))*scale),F(crt.cosf(float(theta)))],dtype=float)
    return value/np.linalg.norm(value)

def anim_half(raw):
    exponent=raw&0x7c00
    out=((exponent+0x1dc00)<<13) if exponent else 0
    out|=((raw&0x8000)<<16)|((raw&0x3ff)<<13)
    return struct.unpack("<f",struct.pack("<I",out))[0]

def endpoint(data, kinds, frame=0, uniform=False):
    if len(kinds)!=56 or len(data)<252 or data[4:28]!=bytes(24):
        raise ValueError("Unsupported mini-header; exact zero-param selected family required")
    count=struct.unpack_from("<I",data)[0]
    if frame not in (0,count):
        raise ValueError("Endpoint only")
    if frame and not uniform:
        raise ValueError("Native sparse final-key decoding is deliberately unavailable")
    result=[]
    for slot,rotation in enumerate(kinds):
        table=28+slot*4
        width=data[table]
        offset=int.from_bytes(data[table+1:table+4],"little")
        at=table+offset
        if offset<=0 or at<252 or at>=len(data):
            raise ValueError("Missing or invalid payload")
        if rotation:
            if width!=12:
                raise ValueError("Unsupported quaternion width")
            if frame:
                for key in range(1,frame+1):
                    if bits(data,at*8+key*47-8,8)!=1:
                        raise ValueError("Expected actual positive one-frame quaternion keys")
            value=quat(data,at*8+frame*47,width)
        else:
            if frame and width!=32:
                raise ValueError("Uniform generated vectors must be float32")
            if width not in (16,32):
                raise ValueError("Unsupported vector width")
            size=3*width//8
            if frame:
                for key in range(1,frame+1):
                    if data[at+key*13-1]!=1:
                        raise ValueError("Expected actual positive one-frame vector keys")
            pos=at+frame*13
            if pos+size>len(data):
                raise ValueError("Vector bounds")
            value=np.array(struct.unpack_from("<3f",data,pos) if width==32 else
                [anim_half(x) for x in struct.unpack_from("<3H",data,pos)],dtype=float)
        if not np.isfinite(value).all():
            raise ValueError("Nonfinite native key")
        result.append(value)
    return result
