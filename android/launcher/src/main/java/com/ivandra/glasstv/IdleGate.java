package com.ivandra.glasstv;
/** Consumes the complete wake gesture, including repeats and key-up. No HOME interception. */
public final class IdleGate {
 private boolean sleeping; private int wakingKey=-1;
 public void sleep(){sleeping=true;wakingKey=-1;}
 public void reset(){sleeping=false;wakingKey=-1;}
 public boolean isSleeping(){return sleeping;}
 public boolean consume(int key,boolean down){
  if(sleeping){sleeping=false;wakingKey=down?key:-1;return true;}
  if(key==wakingKey){if(!down)wakingKey=-1;return true;}
  return false;
 }
}
