<?php
class ExampleProperties {
    public string $example_value { get => "example"; }
    public int $example_sibling = 1;
}
class ExampleOrdinary {
    public function get_example(): int { return 1; }
}
class ExampleEmpty {}
