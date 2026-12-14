package com.ivandra.glasstv.photo;
import java.io.*;import java.security.*;import java.util.*;
/** Imperative alpha restrictions supplement the unchanged published v0.2.0 schema. */
public final class PhotoManifest {
 public final String transferId,manifestSha256,sha256;public final long bytes;private final byte[] original;
 private PhotoManifest(String id,String mh,String hash,long n,byte[] raw){transferId=id;manifestSha256=mh;sha256=hash;bytes=n;original=raw.clone();}
 public byte[] originalBytes(){return original.clone();}
 public static PhotoManifest parse(byte[] raw)throws IOException{
  Map<String,Object> m=StrictJson.object(StrictJson.parse(raw,16384),"protocol","version","transferId","createdBy","photos");
  if(!"ivandra-photo".equals(m.get("protocol"))||!"0.2.0".equals(m.get("version")))throw new IOException("BAD_VERSION");
  String id=StrictJson.string(m.get("transferId"));if(!id.matches("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"))throw new IOException("UUID");
  if(!StrictJson.string(m.get("createdBy")).matches("[A-Za-z0-9][A-Za-z0-9._/-]{0,63}"))throw new IOException("CREATED_BY");
  Object items=m.get("photos");if(!(items instanceof List)||((List<?>)items).isEmpty())throw new IOException("BAD_MANIFEST");if(((List<?>)items).size()!=1)throw new IOException("TOO_MANY_PHOTOS");
  Map<String,Object> p=StrictJson.object(((List<?>)items).get(0),"id","file","mime","width","height","bytes","sha256");
  equal(p.get("id"),"p1");equal(p.get("file"),"photo-1.jpg");equal(p.get("mime"),"image/jpeg");
  if(StrictJson.integer(p.get("width"))!=1920||StrictJson.integer(p.get("height"))!=1080)throw new IOException("BAD_DIMENSIONS");
  long bytes=StrictJson.integer(p.get("bytes"));if(bytes>2097152)throw new IOException("TOO_LARGE");if(bytes<1)throw new IOException("BAD_MANIFEST");
  String hash=StrictJson.string(p.get("sha256"));if(!hash.matches("[0-9a-f]{64}"))throw new IOException("SHA256");
  return new PhotoManifest(id,hash(raw),hash,bytes,raw);
 }
 static void equal(Object v,String wanted)throws IOException{if(!wanted.equals(StrictJson.string(v)))throw new IOException("VALUE");}
 public static String hash(byte[] b){try{byte[] d=MessageDigest.getInstance("SHA-256").digest(b);StringBuilder s=new StringBuilder();for(byte x:d)s.append(String.format(java.util.Locale.ROOT,"%02x",x&255));return s.toString();}catch(NoSuchAlgorithmException e){throw new AssertionError(e);}}
}
