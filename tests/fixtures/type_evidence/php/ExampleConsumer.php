<?php
namespace ExampleConsumer;

use ExampleProvider\ExampleItem as ExampleAlias;

function example_types(
    callable $exampleDirect,
    ?callable $exampleNullable,
    callable|ExampleAlias $exampleChoice
): \ExampleProvider\ExampleItem {
    return new ExampleAlias();
}
