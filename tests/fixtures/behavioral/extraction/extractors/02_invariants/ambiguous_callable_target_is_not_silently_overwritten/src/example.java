class ExampleCalls {
    int example_duplicate(String example_value) { return 1; }
    int example_duplicate(Integer example_value) { return 2; }
    int example_caller() { return example_duplicate(null); }
}
