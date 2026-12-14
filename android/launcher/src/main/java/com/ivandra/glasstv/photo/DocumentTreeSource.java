package com.ivandra.glasstv.photo;
import android.content.ContentResolver;import android.database.Cursor;import android.net.Uri;import android.provider.DocumentsContract;import java.io.*;
/** Adapter only. Caller must select tree and obtain actual grants. No URI-to-ADB path mapping. */
public final class DocumentTreeSource implements PhotoImportStore.Source {
 private final ContentResolver resolver;private final Uri tree;
 public DocumentTreeSource(ContentResolver r,Uri explicitlySelectedTree)throws IOException{if(!DocumentsContract.isTreeUri(explicitlySelectedTree)||!"content".equals(explicitlySelectedTree.getScheme()))throw new IOException("NO_PERMISSION");resolver=r;tree=explicitlySelectedTree;}
 @Override public java.util.Set<String> names()throws IOException{java.util.Set<String> result=new java.util.HashSet<>();Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));try(Cursor c=resolver.query(children,new String[]{DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_MIME_TYPE},null,null,null)){if(c==null)throw new IOException("NO_PERMISSION");while(c.moveToNext()){if(result.size()>1000)throw new IOException("TREE_LIMIT");String n=c.getString(0);if(DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(1))||!result.add(n))throw new IOException("BAD_MANIFEST");}return result;}catch(SecurityException e){throw new IOException("NO_PERMISSION",e);}}
 @Override public InputStream open(String name)throws IOException{
  if(!name.equals("manifest.json")&&!name.equals("photo-1.jpg"))throw new IOException("FIXED_NAME_ONLY");
  String id=DocumentsContract.getTreeDocumentId(tree);Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,id);String found=null;int count=0;
  try(Cursor c=resolver.query(children,new String[]{DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_MIME_TYPE},null,null,null)){
   if(c==null)throw new IOException("NO_PERMISSION");while(c.moveToNext()){if(++count>1000)throw new IOException("TREE_LIMIT");if(name.equals(c.getString(1))){if(found!=null||DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(2)))throw new IOException("AMBIGUOUS_NAME");found=c.getString(0);}}
   if(found==null)throw new IOException("MISSING_FILE");InputStream in=resolver.openInputStream(DocumentsContract.buildDocumentUriUsingTree(tree,found));if(in==null)throw new IOException("NO_PERMISSION");return in;
  }catch(SecurityException e){throw new IOException("NO_PERMISSION",e);}
 }
}
