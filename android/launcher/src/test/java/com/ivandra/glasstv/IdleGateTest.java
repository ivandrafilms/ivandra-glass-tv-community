package com.ivandra.glasstv;
import org.junit.Test;import static org.junit.Assert.*;
public class IdleGateTest {
 @Test public void awakePassesKeys(){assertFalse(new IdleGate().consume(23,true));}
 @Test public void wakeConsumesDownRepeatAndUp(){IdleGate g=new IdleGate();g.sleep();assertTrue(g.consume(23,true));assertTrue(g.consume(23,true));assertTrue(g.consume(23,false));assertFalse(g.consume(23,true));}
 @Test public void backWakeIsConsumed(){IdleGate g=new IdleGate();g.sleep();assertTrue(g.consume(4,true));assertTrue(g.consume(4,false));}
 @Test public void loneUpDoesNotBlockNextGesture(){IdleGate g=new IdleGate();g.sleep();assertTrue(g.consume(23,false));assertFalse(g.consume(23,true));}
}
