/** Each probe sees A on the left and B on the right. Distinct helper classes isolate cases. */
public class Cases {
    static class A {}
    static class B {}
    static void probe(Object left, Object right) {
        if (!(left instanceof A && right instanceof B)) throw new AssertionError();
    }
    static class Box {
        Object v;
        void put(Object x) { v=x; }
        Object get() { return v; }
    }
    static void box() {
        Box a=new Box(), b=new Box();
        a.put(new A()); b.put(new B());
        probe(a.get(), b.get());
    }
    static Object id(Object x) { return x; }
    static void direct() { probe(id(new A()), id(new B())); }
    static Object wrap(Object x) { return pass(x); }
    static Object pass(Object x) { return x; }
    static void wrapped() { probe(wrap(new A()), wrap(new B())); }
    static class Cell<T> {
        T value;
        Cell(T x) { value=x; }
        T get() { return value; }
    }
    static void generic() {
        Cell<A> a=new Cell<>(new A()); Cell<B> b=new Cell<>(new B());
        probe(a.get(), b.get());
    }
    static class Holder { Object value; }
    static class Maker {
        Holder make(Object x) { Holder h=new Holder(); h.value=x; return h; }
    }
    static void factory() {
        Maker a=new Maker(), b=new Maker();
        probe(a.make(new A()).value, b.make(new B()).value);
    }
    static class Slot { Object value; }
    static Slot allocate(Object x) { Slot s=new Slot(); s.value=x; return s; }
    static void shared() { probe(allocate(new A()).value, allocate(new B()).value); }
    static class Chain {
        Object step(Object x, int n) { return n==0 ? x : step(x,n-1); }
    }
    static void recursion() {
        probe(new Chain().step(new A(),2),new Chain().step(new B(),2));
    }
    interface Source { Object get(); }
    static class First implements Source { public Object get() {return new A();} }
    static class Second implements Source { public Object get() {return new B();} }
    static Object call(Source s) { return s.get(); }
    static void dispatch() { probe(call(new First()),call(new Second())); }
    static class Inner { Object v; }
    static class Outer {
        Inner i=new Inner();
        void write(Object x) {i.v=x;}
        Object read() {return i.v;}
    }
    static void nested() {
        Outer a=new Outer(), b=new Outer(); a.write(new A()); b.write(new B());
        probe(a.read(),b.read());
    }
    static class Relay { Object echo(Object x) {return x;} }
    static void single() {
        Relay r=new Relay(); probe(r.echo(new A()),r.echo(new B()));
    }
    public static void main(String[] args) {
        box(); direct(); wrapped(); generic(); factory(); shared(); recursion(); dispatch(); nested(); single();
    }
}
