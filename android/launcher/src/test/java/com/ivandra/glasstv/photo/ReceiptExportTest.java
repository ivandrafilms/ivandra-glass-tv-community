package com.ivandra.glasstv.photo;
import org.junit.*;import java.io.*;import static org.junit.Assert.*;
public class ReceiptExportTest {
 byte[] receipt={1,2,3};
 @Test public void correctBytesReadBack()throws Exception{ByteArrayOutputStream out=new ByteArrayOutputStream();ReceiptExport.verifiedWrite(receipt,new ReceiptExport.Destination(){public OutputStream write(){return out;}public InputStream read(){return new ByteArrayInputStream(out.toByteArray());}});assertArrayEquals(receipt,out.toByteArray());}
 @Test public void truncatedWriteNotSuccess()throws Exception{try{ReceiptExport.verifiedWrite(receipt,new ReceiptExport.Destination(){public OutputStream write(){return new ByteArrayOutputStream();}public InputStream read(){return new ByteArrayInputStream(new byte[]{1});}});fail();}catch(IOException e){assertEquals("READBACK_MISMATCH",e.getMessage());}}
 @Test public void noWritePermissionNotSuccess()throws Exception{try{ReceiptExport.verifiedWrite(receipt,new ReceiptExport.Destination(){public OutputStream write()throws IOException{throw new IOException("NO_PERMISSION");}public InputStream read(){fail();return null;}});fail();}catch(IOException e){assertEquals("NO_PERMISSION",e.getMessage());}}
 @Test public void noReadbackNotSuccess()throws Exception{try{ReceiptExport.verifiedWrite(receipt,new ReceiptExport.Destination(){public OutputStream write(){return new ByteArrayOutputStream();}public InputStream read(){return null;}});fail();}catch(IOException e){assertEquals("NO_READBACK",e.getMessage());}}
}
