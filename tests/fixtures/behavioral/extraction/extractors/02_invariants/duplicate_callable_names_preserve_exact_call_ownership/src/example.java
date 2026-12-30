class ExampleCalls {
    int example_target() { return 1; }
    int example_duplicate() { return example_target(); }
    int example_duplicate(int example_value) { return example_target(); }
}
