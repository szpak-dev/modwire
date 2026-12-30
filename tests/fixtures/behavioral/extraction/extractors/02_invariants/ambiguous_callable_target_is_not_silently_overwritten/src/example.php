<?php
function example_duplicate() { return 1; }
function example_duplicate() { return 2; }
function example_caller() { return example_duplicate(); }
