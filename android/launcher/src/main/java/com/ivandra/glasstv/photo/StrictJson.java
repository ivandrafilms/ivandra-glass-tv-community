package com.ivandra.glasstv.photo;
import android.util.JsonReader;import android.util.JsonToken;import java.io.*;import java.nio.charset.*;import java.math.BigDecimal;import java.util.*;
/** Bounded strict UTF8 JSON, preserving duplicate-key detection before object construction. */
final class StrictJson {
 static final class NumberToken {final String raw;NumberToken(String s){raw=s;}}
 static Object parse(byte[] b,int limit)throws IOException{
  if(b.length>limit||b.length==0)throw new IOException("JSON_SIZE");
  if(b.length>=3&&(b[0]&255)==239&&(b[1]&255)==187&&(b[2]&255)==191)throw new IOException("BOM");
  String s;try{s=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(java.nio.ByteBuffer.wrap(b)).toString();}catch(CharacterCodingException e){throw new IOException("UTF8",e);}
  JsonReader r=new JsonReader(new StringReader(s));r.setLenient(false);Object o=value(r,0);if(r.peek()!=JsonToken.END_DOCUMENT)throw new IOException("TRAILING_JSON");r.close();return o;
 }
 static Object value(JsonReader r,int depth)throws IOException{
  if(depth>8)throw new IOException("JSON_DEPTH");
  switch(r.peek()){
   case BEGIN_OBJECT:Map<String,Object> m=new LinkedHashMap<>();r.beginObject();while(r.hasNext()){String k=r.nextName();if(m.containsKey(k))throw new IOException("DUPLICATE_KEY");m.put(k,value(r,depth+1));}r.endObject();return m;
   case BEGIN_ARRAY:List<Object> a=new ArrayList<>();r.beginArray();while(r.hasNext())a.add(value(r,depth+1));r.endArray();return a;
   case STRING:return r.nextString();
   case NUMBER:return new NumberToken(r.nextString());
   case BOOLEAN:return r.nextBoolean();case NULL:r.nextNull();return null;
   default:throw new IOException("JSON_TOKEN");
  }
 }
 @SuppressWarnings("unchecked") static Map<String,Object> object(Object o,String... keys)throws IOException{if(!(o instanceof Map))throw new IOException("OBJECT");Map<String,Object> m=(Map<String,Object>)o;if(!m.keySet().equals(new HashSet<>(Arrays.asList(keys))))throw new IOException("KEYS");return m;}
 static String string(Object o)throws IOException{if(!(o instanceof String))throw new IOException("STRING");return (String)o;}
 static long integer(Object o)throws IOException{if(!(o instanceof NumberToken)||!((NumberToken)o).raw.matches("-?(0|[1-9][0-9]*)"))throw new IOException("INTEGER");try{return Long.parseLong(((NumberToken)o).raw);}catch(NumberFormatException e){throw new IOException("INTEGER",e);}}
}
