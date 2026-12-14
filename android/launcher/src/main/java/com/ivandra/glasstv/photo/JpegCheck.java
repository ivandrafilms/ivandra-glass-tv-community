package com.ivandra.glasstv.photo;
import android.graphics.*;import java.io.*;
/** Canonical JPEG boundary audit: JFIF baseline, no EXIF/GPS/ICC/comment/Adobe payloads. */
final class JpegCheck {
 static void validate(byte[] b)throws IOException{
  if(b.length<4||(b[0]&255)!=255||(b[1]&255)!=216)throw new IOException("BAD_IMAGE");
  int pos=2;boolean baseline=false,jfif=false,sos=false;
  while(pos<b.length){if((b[pos++]&255)!=255)throw new IOException("JPEG_MARKER");while(pos<b.length&&(b[pos]&255)==255)pos++;if(pos>=b.length)throw new IOException("TRUNCATED");int marker=b[pos++]&255;
   if(marker==217)break;if(marker==0||marker==216||marker>=208&&marker<=215)throw new IOException("JPEG_STRUCTURE");
   if(pos+2>b.length)throw new IOException("TRUNCATED");int n=((b[pos]&255)<<8)|(b[pos+1]&255);if(n<2||pos+n>b.length)throw new IOException("TRUNCATED");
   if(marker==224){if(n!=16||b[pos+14]!=0||b[pos+15]!=0||b[pos+2]!='J'||b[pos+3]!='F'||b[pos+4]!='I'||b[pos+5]!='F'||b[pos+6]!=0)throw new IOException("NON_JFIF");jfif=true;}
   if(marker>=225&&marker<=239||marker==254)throw new IOException("METADATA");
   if(marker==192){if(n!=17||(b[pos+2]&255)!=8||(b[pos+7]&255)!=3)throw new IOException("BASELINE_COLOR");int h=((b[pos+3]&255)<<8)|(b[pos+4]&255),w=((b[pos+5]&255)<<8)|(b[pos+6]&255);if(w!=1920||h!=1080)throw new IOException("BAD_DIMENSIONS");baseline=true;}
   else if(marker>=193&&marker<=207&&marker!=196&&marker!=200&&marker!=204)throw new IOException("NOT_BASELINE");
   pos+=n;if(marker==218){sos=true;break;}
  }
  if(!jfif||!baseline||!sos||(b[b.length-2]&255)!=255||(b[b.length-1]&255)!=217)throw new IOException("BAD_IMAGE");
  // Entropy markers: prohibit appended metadata and truncated scans after SOS.
  for(int i=pos;i<b.length-2;i++)if((b[i]&255)==255){int next=b[++i]&255;if(next!=0&&next!=255&&!(next>=208&&next<=215))throw new IOException("SCAN_MARKER");}
  BitmapFactory.Options o=new BitmapFactory.Options();o.inJustDecodeBounds=true;BitmapFactory.decodeByteArray(b,0,b.length,o);if(o.outWidth!=1920||o.outHeight!=1080)throw new IOException("BAD_DIMENSIONS");
  o.inJustDecodeBounds=false;o.inSampleSize=8;Bitmap decoded=BitmapFactory.decodeByteArray(b,0,b.length,o);if(decoded==null)throw new IOException("BAD_IMAGE");decoded.recycle();
 }
}
