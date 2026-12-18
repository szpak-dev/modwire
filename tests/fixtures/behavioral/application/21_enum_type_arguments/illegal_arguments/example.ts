enum ExampleMode { EXAMPLE_FIRST, EXAMPLE_SECOND }
interface ExampleFields {
  example_partial: ExampleMode.EXAMPLE_FIRST<number> | ExampleMode.EXAMPLE_SECOND;
}
