package com.ivandra.glasstv.photo;
import android.util.AtomicFile;import org.json.*;import java.io.*;import java.util.*;
/** Offline transactional core. Caller supplies exact named streams via ContentResolver later.
 * No URI/path inference, staging deletion, exported receiver or real device integration here.
 * Call on a worker, serialize per store instance. Preview confirmation must precede commit. */
public final class PhotoImportStore {
 public interface Source {InputStream open(String fixedName)throws IOException;default java.util.Set<String> names()throws IOException{return new java.util.HashSet<>(java.util.Arrays.asList("manifest.json","photo-1.jpg"));}}
 public interface Activation {/** null restores the synthetic/no-photo fallback after failed first promotion. */void activate(File validatedCommittedImage)throws IOException;}
 public interface Confirmation {boolean confirm(File privateValidatedImage)throws IOException;}
 public interface Checkpoint {void at(String point)throws IOException;}
 public interface DirectorySync {void sync(File dir)throws IOException;}
 private final DirectorySync directorySync;
 private final File dir;private final AtomicFile state;private final Checkpoint hook;
 public PhotoImportStore(File privateDir)throws IOException{this(privateDir,p->{});}
 public PhotoImportStore(File privateDir,Checkpoint h)throws IOException{this(privateDir,h,PhotoImportStore::realDirectorySync);}
 public PhotoImportStore(File privateDir,Checkpoint h,DirectorySync sync)throws IOException{directorySync=sync;dir=privateDir;hook=h;if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("STORAGE_ERROR");state=new AtomicFile(new File(dir,"committed-state.json"));}
 private JSONObject read()throws IOException{try{if(!state.getBaseFile().exists()&&!new File(state.getBaseFile()+".bak").exists())return new JSONObject().put("accepted",new JSONObject());try(InputStream in=state.openRead()){return new JSONObject(new String(bounded(in,1048576),java.nio.charset.StandardCharsets.UTF_8));}}catch(JSONException e){throw new IOException("CORRUPT_JOURNAL",e);}}
 private static byte[] manifestBytes(InputStream in)throws IOException{try{return bounded(in,16384);}catch(IOException e){if("TOO_LARGE".equals(e.getMessage()))throw new IOException("BAD_MANIFEST",e);throw e;}}
 private static byte[] bounded(InputStream in,int max)throws IOException{ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[8192];int n;while((n=in.read(b,0,Math.min(b.length,max+1-out.size())))!=-1){out.write(b,0,n);if(out.size()>max)throw new IOException("TOO_LARGE");}return out.toByteArray();}
 private static String receipt(PhotoManifest m,String status)throws IOException{try{return new JSONObject().put("protocol","ivandra-photo-receipt").put("version","0.2.0").put("transferId",m.transferId).put("manifestSha256",m.manifestSha256).put("status",status).put("code","OK").put("photos",new JSONArray().put(new JSONObject().put("id","p1").put("code","OK"))).toString();}catch(JSONException e){throw new IOException(e);}}
 /** Fixture/core overload: explicit no-op activation, not proof of a displayed UI. */
 synchronized String importFrom(Source source,Confirmation confirmation)throws IOException{return importFrom(source,confirmation,f->{});}
 public synchronized String importFrom(Source source,Confirmation confirmation,Activation activation)throws IOException{
  final PhotoManifest m;try(InputStream in=source.open("manifest.json")){m=PhotoManifest.parse(manifestBytes(in));}
  java.util.Set<String> names=new java.util.HashSet<>(source.names());names.remove("receipt.json");if(!names.equals(new java.util.HashSet<>(java.util.Arrays.asList("manifest.json","photo-1.jpg"))))throw new IOException("BAD_MANIFEST");
  JSONObject old=read();try{
   JSONObject history=old.getJSONObject("accepted");if(history.has(m.transferId)){if(!history.getString(m.transferId).equals(m.manifestSha256))throw new IOException("CONFLICT");validatePersisted(old);directorySync.sync(dir);return receipt(m,"ALREADY_ACCEPTED");}
   if(old.has("pendingManifest")){PhotoManifest pending=PhotoManifest.parse(old.getString("pendingManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8));if(pending.transferId.equals(m.transferId)){if(!pending.manifestSha256.equals(m.manifestSha256))throw new IOException("CONFLICT");if(new File(dir,old.getString("pendingFile")).isFile()){finishPending(old,activation);return receipt(m,"ALREADY_ACCEPTED");}
    // Missing private candidate: rebuild from selected source and require confirmation again.
    // Preserve previous active journal until a new validated candidate is ready.
}}
   if(dir.getUsableSpace()<m.bytes+1048576L)throw new IOException("STORAGE_ERROR");
   File target=new File(dir,m.transferId+"-"+m.manifestSha256+".jpg");File temp=new File(dir,"pending-"+UUID.randomUUID()+".tmp");
   try{copyVerified(source,m,temp);validatePrivateFile(temp,m);hook.at("COPIED_PRIVATE");
    if(!confirmation.confirm(temp))throw new IOException("USER_CANCELLED");hook.at("CONFIRMED");
    if(!temp.renameTo(target))throw new IOException("STORAGE_ERROR");directorySync.sync(dir);hook.at("PUBLISHED_PRIVATE");
    JSONObject pending=new JSONObject(old.toString());pending.put("pendingFile",target.getName()).put("pendingManifest",new String(m.originalBytes(),java.nio.charset.StandardCharsets.UTF_8));
    writeState(pending,"BEFORE_COMMIT");hook.at("AFTER_COMMIT");
    finishPending(pending,activation);
    // Previous immutable image deliberately retained; safe GC policy is not implemented yet.
    return receipt(m,"ACCEPTED");
   }finally{if(temp.exists())temp.delete();}
  }catch(JSONException e){throw new IOException("CORRUPT_JOURNAL",e);}
 }
 /** Source copy uses an 8 KiB buffer and digest, never two full JPEG byte arrays. */
 private static void copyVerified(Source source,PhotoManifest m,File temp)throws IOException{
  final java.security.MessageDigest digest;try{digest=java.security.MessageDigest.getInstance("SHA-256");}catch(java.security.NoSuchAlgorithmException e){throw new AssertionError(e);}
  long total=0;byte[] buffer=new byte[8192];
  try(InputStream in=source.open("photo-1.jpg");FileOutputStream out=new FileOutputStream(temp)){int n;while((n=in.read(buffer,0,(int)Math.min(buffer.length,2097153L-total)))!=-1){total+=n;if(total>2097152)throw new IOException("TOO_LARGE");out.write(buffer,0,n);digest.update(buffer,0,n);}out.getFD().sync();}
  if(total!=m.bytes)throw new IOException("HASH_MISMATCH");StringBuilder hex=new StringBuilder();for(byte value:digest.digest())hex.append(String.format(java.util.Locale.ROOT,"%02x",value&255));if(!hex.toString().equals(m.sha256))throw new IOException("HASH_MISMATCH");
 }
 private static void validatePrivateFile(File f,PhotoManifest m)throws IOException{
  long size=f.length();if(size!=m.bytes||size<1||size>2097152)throw new IOException("CORRUPT_ACTIVE");
  byte[] data=new byte[(int)size];try(InputStream in=new FileInputStream(f)){int at=0;while(at<data.length){int n=in.read(data,at,data.length-at);if(n<0)throw new IOException("CORRUPT_ACTIVE");at+=n;}if(in.read()!=-1)throw new IOException("CORRUPT_ACTIVE");}
  if(!PhotoManifest.hash(data).equals(m.sha256))throw new IOException("CORRUPT_ACTIVE");JpegCheck.validate(data);
 }
 private void writeState(JSONObject j,String checkpoint)throws IOException{byte[] data=j.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);if(data.length>1048576)throw new IOException("JOURNAL_LIMIT");FileOutputStream out=null;try{out=state.startWrite();out.write(data);out.getFD().sync();if(checkpoint!=null)hook.at(checkpoint);state.finishWrite(out);out=null;}finally{if(out!=null)state.failWrite(out);}directorySync.sync(dir);}
 private void finishPending(JSONObject j,Activation activation)throws IOException{
  try{
   PhotoManifest m=PhotoManifest.parse(j.getString("pendingManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8));
   File candidate=validatedFile(j.getString("pendingFile"),m);
   try{activation.activate(candidate);hook.at("AFTER_ACTIVATION");}catch(IOException failure){try{activation.activate(j.has("activeFile")?validatedFile(j.getString("activeFile"),PhotoManifest.parse(j.getString("activeManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8))):null);}catch(IOException restore){failure.addSuppressed(restore);}throw failure;}
   JSONObject next=new JSONObject(j.toString());next.put("activeFile",candidate.getName()).put("activeManifest",j.getString("pendingManifest"));next.getJSONObject("accepted").put(m.transferId,m.manifestSha256);next.remove("pendingFile");next.remove("pendingManifest");
   try{writeState(next,"BEFORE_PROMOTION");hook.at("AFTER_PROMOTION");}catch(IOException error){
    // A failed finalization must not switch the durable selection. Restore previous journal.
    try{writeState(j,null);}catch(IOException restore){error.addSuppressed(restore);}
    try{activation.activate(j.has("activeFile")?validatedFile(j.getString("activeFile"),PhotoManifest.parse(j.getString("activeManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8))):null);}catch(IOException restore){error.addSuppressed(restore);}
    throw error;
   }
  }catch(JSONException e){throw new IOException("CORRUPT_JOURNAL",e);}
 }
 private File validatedFile(String n,PhotoManifest m)throws IOException{if(!n.equals(m.transferId+"-"+m.manifestSha256+".jpg"))throw new IOException("CORRUPT_JOURNAL");File f=new File(dir,n);if(!f.isFile())throw new IOException("MISSING_ACTIVE");validatePrivateFile(f,m);return f;}
 private static void realDirectorySync(File dir)throws IOException{java.io.FileDescriptor fd=null;try{fd=android.system.Os.open(dir.getAbsolutePath(),android.system.OsConstants.O_RDONLY,0);android.system.Os.fsync(fd);}catch(android.system.ErrnoException e){throw new IOException("DIRECTORY_SYNC",e);}finally{if(fd!=null)try{android.system.Os.close(fd);}catch(android.system.ErrnoException ignored){}}}
 private void validatePersisted(JSONObject j)throws IOException{try{if(!j.has("activeManifest"))throw new IOException("MISSING_ACTIVE");PhotoManifest m=PhotoManifest.parse(j.getString("activeManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8));validatedFile(j.getString("activeFile"),m);}catch(JSONException e){throw new IOException("CORRUPT_JOURNAL",e);}}
 /** Regenerates from private commit only, with no staging/source access. */
 public synchronized String committedReceipt()throws IOException{JSONObject j=read();if(j.has("pendingFile"))throw new IOException("ACTIVATION_PENDING");validatePersisted(j);directorySync.sync(dir);try{PhotoManifest m=PhotoManifest.parse(j.getString("activeManifest").getBytes(java.nio.charset.StandardCharsets.UTF_8));return receipt(m,"ALREADY_ACCEPTED");}catch(JSONException e){throw new IOException("CORRUPT_JOURNAL",e);}}
 /** Recovery cleanup ONLY inside this store directory after verified current commit.
  * No staging, URI tree, PC original, or unrelated file is touched. Failures leave garbage,
  * never remove or revert the active pointer. Run on serialized worker, not during import. */
 public synchronized int cleanupCommittedGarbage()throws IOException{
  JSONObject j=read();validatePersisted(j);if(j.has("pendingFile"))throw new IOException("ACTIVATION_PENDING");directorySync.sync(dir);File active=activeImage();int removed=0;
  File[] files=dir.listFiles();if(files==null)throw new IOException("STORAGE_ERROR");
  for(File f:files){String name=f.getName();if(f.equals(active)||!f.isFile())continue;
   boolean immutable=name.matches("[0-9a-f-]{36}-[0-9a-f]{64}\\.jpg");
   boolean temporary=name.matches("pending-[0-9a-f-]{36}\\.tmp");
   if(immutable||temporary){hook.at("BEFORE_GC_DELETE");if(f.delete())removed++;}
  }
  directorySync.sync(dir);return removed;
 }
 /** Restart recovery uses the validated private commit, never untrusted staging bytes. */
 public synchronized void recoverActivation(Activation activation)throws IOException{JSONObject j=read();directorySync.sync(dir);if(j.has("pendingFile"))finishPending(j,activation);}
 /** Checked activation path for UI; corruption never silently becomes a displayed new image. */
 public synchronized File checkedActiveImage()throws IOException{JSONObject j=read();if(!j.has("activeFile"))return null;validatePersisted(j);return activeImage();}
 public synchronized File activeImage()throws IOException{try{JSONObject j=read();if(!j.has("activeFile"))return null;String n=j.getString("activeFile");if(!n.matches("[0-9a-f-]{36}-[0-9a-f]{64}\\.jpg"))throw new IOException("CORRUPT_JOURNAL");File f=new File(dir,n);if(!f.isFile())throw new IOException("MISSING_ACTIVE");return f;}catch(JSONException e){throw new IOException(e);}}
}
