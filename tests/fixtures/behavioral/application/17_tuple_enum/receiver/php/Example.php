<?php
enum ExampleValues: int { case EXAMPLE = 1; }
class ExampleReceiver {
    public int $EXAMPLE;
    public function example(): void { $this->EXAMPLE = 2; }
}
