<?php
function example_target() { return 1; }
function example_duplicate() { return example_target(); }
function example_duplicate() { return example_target(); }
