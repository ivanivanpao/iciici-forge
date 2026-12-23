extends GutTest

func test_add_increases_by_one():
	var c = preload("res://counter.gd").new()
	c.add()
	assert_eq(c.value, 1)
