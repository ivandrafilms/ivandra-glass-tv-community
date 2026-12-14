package com.ivandra.glasstv.photo;
import java.io.*;import java.util.Arrays;
/** Destination chosen explicitly by caller. Success means bytes read back, not remote receipt. */
public final class ReceiptExport {
 public interface Destination{OutputStream write()throws IOException;InputStream read()throws IOException;}
 public static void verifiedWrite(byte[] receipt,Destination destination)throws IOException{
  if(receipt.length>4096)throw new IOException("RECEIPT_SIZE");
  try(OutputStream out=destination.write()){if(out==null)throw new IOException("NO_PERMISSION");out.write(receipt);out.flush();}
  try(InputStream in=destination.read()){if(in==null)throw new IOException("NO_READBACK");ByteArrayOutputStream check=new ByteArrayOutputStream();byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1){check.write(b,0,n);if(check.size()>4096)throw new IOException("READBACK_SIZE");}if(!Arrays.equals(receipt,check.toByteArray()))throw new IOException("READBACK_MISMATCH");}
 }
}
