package com.ivandra.glasstv.photo;
import org.junit.*;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.Config;import java.nio.charset.StandardCharsets;import java.io.*;import static org.junit.Assert.*;
@RunWith(RobolectricTestRunner.class) @Config(sdk=25)
public class ParserApi25Test {
 String json="{\"protocol\":\"ivandra-photo\",\"version\":\"0.2.0\",\"transferId\":\"12345678-1234-4123-8123-123456789012\",\"createdBy\":\"fixture/1\",\"photos\":[{\"id\":\"p1\",\"file\":\"photo-1.jpg\",\"mime\":\"image/jpeg\",\"width\":1920,\"height\":1080,\"bytes\":1,\"sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\"}]}";
 @Test public void strictReaderUsesApi25()throws Exception{assertEquals(1,PhotoManifest.parse(json.getBytes(StandardCharsets.UTF_8)).bytes);}
 @Test public void duplicateRootKeysApi25()throws Exception{try{PhotoManifest.parse(json.replace("\"protocol\":","\"protocol\":\"ivandra-photo\",\"protocol\":").getBytes(StandardCharsets.UTF_8));fail();}catch(IOException e){assertEquals("DUPLICATE_KEY",e.getMessage());}}
 @Test public void arbitraryPathApi25()throws Exception{try{PhotoManifest.parse(json.replace("photo-1.jpg","../photo-1.jpg").getBytes(StandardCharsets.UTF_8));fail();}catch(IOException e){assertEquals("VALUE",e.getMessage());}}
}
