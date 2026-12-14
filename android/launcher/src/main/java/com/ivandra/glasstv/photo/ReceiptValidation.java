package com.ivandra.glasstv.photo;
import java.io.*;import java.util.*;
/** Offline reference cross-check, not proof of sender origin or device transport. */
public final class ReceiptValidation {
 private static final Set<String> CODES=new HashSet<>(Arrays.asList("OK","BAD_VERSION","BAD_MANIFEST","TOO_LARGE","HASH_MISMATCH","BAD_IMAGE","BAD_DIMENSIONS","NO_PERMISSION","USER_CANCELLED","STORAGE_ERROR","CONFLICT","TOO_MANY_PHOTOS"));
 public static String classify(byte[] originalManifest,byte[] receipt,boolean manual){
  if(receipt==null)return manual?"MANUAL_REPORTED_NO_MACHINE_ACK":"IMPORT_PENDING_ACK";
  try{
   PhotoManifest m=PhotoManifest.parse(originalManifest);
   Map<String,Object> r=StrictJson.object(StrictJson.parse(receipt,4096),"protocol","version","transferId","manifestSha256","status","code","photos");
   PhotoManifest.equal(r.get("protocol"),"ivandra-photo-receipt");PhotoManifest.equal(r.get("version"),"0.2.0");
   if(!m.transferId.equals(StrictJson.string(r.get("transferId")))||!m.manifestSha256.equals(StrictJson.string(r.get("manifestSha256"))))throw new IOException("CORRELATION");
   String status=StrictJson.string(r.get("status")),code=StrictJson.string(r.get("code"));if(!CODES.contains(code))throw new IOException("CODE");Object photos=r.get("photos");if(!(photos instanceof List)||((List<?>)photos).size()>3)throw new IOException("PHOTOS");
   Set<String> ids=new HashSet<>();List<String> list=new ArrayList<>();boolean allOk=true;
   for(Object v:(List<?>)photos){Map<String,Object> p=StrictJson.object(v,"id","code");String id=StrictJson.string(p.get("id")),c=StrictJson.string(p.get("code"));if(!Arrays.asList("p1","p2","p3").contains(id)||!ids.add(id)||!CODES.contains(c))throw new IOException("PHOTO");list.add(id);allOk&=c.equals("OK");}
   if(status.equals("ACCEPTED")||status.equals("ALREADY_ACCEPTED")){if(!code.equals("OK")||!allOk||!list.equals(Arrays.asList("p1")))throw new IOException("ACCEPTED");return status.equals("ACCEPTED")?"VERIFIED_ACCEPTED":"VERIFIED_ALREADY_ACCEPTED";}
   if(!status.equals("REJECTED")||code.equals("OK")||!new HashSet<>(Arrays.asList("p1")).containsAll(ids))throw new IOException("REJECTED");return "VERIFIED_REJECTED";
  }catch(IOException|RuntimeException e){return "ACK_INVALID";}
 }
}
