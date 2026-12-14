package com.ivandra.glasstv;
import android.graphics.*;import android.graphics.drawable.Drawable;
/** Synthetic offline fallback; no family assets, downloads, photo transport or large bitmap. */
public final class SyntheticBackdrop extends Drawable {
 private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
 @Override public void draw(Canvas c){android.graphics.Rect b=getBounds();int w=b.width(),h=b.height();
  paint.setShader(new LinearGradient(0,0,0,h,new int[]{0xff17233e,0xff7c566d,0xffddad89},null,Shader.TileMode.CLAMP));c.drawRect(b,paint);paint.setShader(null);
  Path p=new Path();p.moveTo(0,h*.65f);p.cubicTo(w*.2f,h*.4f,w*.4f,h*.75f,w*.65f,h*.56f);p.cubicTo(w*.8f,h*.45f,w*.9f,h*.6f,w,h*.54f);p.lineTo(w,h);p.lineTo(0,h);p.close();paint.setColor(0xff46384f);c.drawPath(p,paint);
  p.reset();p.moveTo(0,h*.8f);p.cubicTo(w*.2f,h*.7f,w*.6f,h*.9f,w,h*.72f);p.lineTo(w,h);p.lineTo(0,h);p.close();paint.setColor(0xff151422);c.drawPath(p,paint);
 }
 @Override public void setAlpha(int alpha){paint.setAlpha(alpha);invalidateSelf();}
 @Override public void setColorFilter(ColorFilter f){paint.setColorFilter(f);invalidateSelf();}
 @Override public int getOpacity(){return PixelFormat.OPAQUE;}
}
