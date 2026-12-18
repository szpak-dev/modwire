class ExampleOuter {
  void exampleRun() {
    exampleOuter(exampleInner());
    Runnable exampleTask = () -> exampleInside();
    new ExampleBase() { void exampleOverride() { exampleNested(); } };
    exampleAfter();
  }
}
