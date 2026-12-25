// Command ordersctl is the CLI over the orders service.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"

	"example.test/orders"
	"example.test/orders/internal/store"
)

func main() {
	os.Exit(run(os.Args[1:]))
}

func run(args []string) int {
	fs := flag.NewFlagSet("ordersctl", flag.ContinueOnError)
	dataPath := fs.String("data", "", "JSON file used to persist orders")
	if err := fs.Parse(args); err != nil {
		return 1
	}
	rest := fs.Args()
	if len(rest) == 0 {
		fmt.Fprintln(os.Stderr, "usage: ordersctl [--data FILE] <create|get|list> ...")
		return 1
	}
	st, err := store.LoadFile(*dataPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, "load:", err)
		return 1
	}
	svc := orders.New(st)
	ctx := context.Background()

	switch rest[0] {
	case "create":
		cf := flag.NewFlagSet("create", flag.ContinueOnError)
		id := cf.String("id", "", "order id")
		customer := cf.String("customer", "", "customer")
		sku := cf.String("sku", "", "sku")
		qty := cf.Int("qty", 0, "quantity")
		if err := cf.Parse(rest[1:]); err != nil {
			return 1
		}
		order, err := svc.Create(ctx, orders.CreateRequest{
			ID: *id, Customer: *customer, SKU: *sku, Quantity: *qty,
		})
		if err != nil {
			return exitCode(err)
		}
		if err := st.SaveFile(*dataPath); err != nil {
			return 1
		}
		out, _ := json.Marshal(order)
		fmt.Println(string(out))
		return 0
	case "get":
		gf := flag.NewFlagSet("get", flag.ContinueOnError)
		id := gf.String("id", "", "order id")
		if err := gf.Parse(rest[1:]); err != nil {
			return 1
		}
		order, err := svc.Get(ctx, *id)
		if err != nil {
			return exitCode(err)
		}
		out, _ := json.Marshal(order)
		fmt.Println(string(out))
		return 0
	case "list":
		list, err := svc.List(ctx)
		if err != nil {
			return exitCode(err)
		}
		out, _ := json.Marshal(list)
		fmt.Println(string(out))
		return 0
	default:
		fmt.Fprintln(os.Stderr, "unknown command:", rest[0])
		return 1
	}
}

// exitCode maps a service error to the CLI contract:
// 0 ok, 2 invalid input, 3 not found, 4 conflict, 1 anything else.
func exitCode(err error) int {
	msg := err.Error()
	switch {
	case strings.Contains(msg, "invalid"):
		return 2
	case strings.Contains(msg, "not found"):
		return 3
	case strings.Contains(msg, "conflict"):
		return 4
	default:
		return 1
	}
}
