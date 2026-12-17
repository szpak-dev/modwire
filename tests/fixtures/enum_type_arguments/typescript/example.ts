enum ExampleFirst { EXAMPLE_START = 'example_start', EXAMPLE_END = 'example_end' }
enum ExampleSecond { EXAMPLE_START = 'example_start' }

interface ExampleFields {
    example_single: ExampleFirst.EXAMPLE_END;
    example_many: ExampleSecond.EXAMPLE_START | ExampleFirst.EXAMPLE_START | ExampleSecond.EXAMPLE_START;
    example_partial: Array<ExampleFirst.EXAMPLE_END | ExampleFirst.EXAMPLE_MISSING | ExampleSecond.EXAMPLE_START>;
}
