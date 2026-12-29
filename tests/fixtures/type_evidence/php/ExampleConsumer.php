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

function example_explicit(): VoId {}
function example_missing() {}
function example_named(): \Example\Void { throw new \Exception(); }
function example_never(): never { throw new \Exception(); }
